"""Offline playback tests using the checked-in Dashboard lesson."""

import json
from pathlib import Path
import unittest

from operator_stub.recorded_playback import (
    PlaybackError,
    PlaybackErrorCode as Error,
    PlaybackEvent as Event,
    PlaybackState,
    PlaybackStatus as Status,
)


TESTS = Path(__file__).resolve().parent
LESSON = TESTS / "integration" / "fixtures" / "dashboard_lesson.json"
EMPTY_SNAPSHOT = TESTS.parent / "contracts/dashboard/v1/examples/valid/snapshot-empty.json"


class RecordedPlaybackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lesson = json.loads(LESSON.read_text(encoding="utf-8"))
        cls.snapshot = lesson["snapshot"]
        cls.updates = lesson["updates"]

    def setUp(self):
        self.initial_sequence = self.snapshot["sequence"]
        self.first_update = self.updates[0]["sequence"]
        self.final_sequence = self.updates[-1]["sequence"]
        self.ready = PlaybackState.from_recording(self.initial_sequence, self.final_sequence)

    def test_play_back_lesson_with_pause_and_explicit_finish(self):
        self.assertEqual(self.ready.status, Status.READY)
        running = self.ready.transition(Event.START)
        first = running.transition(Event.RECORD, sequence=self.first_update)
        paused = first.transition(Event.PAUSE)
        self.assertEqual(paused.status, Status.PAUSED)
        self.assertEqual(paused.sequence, self.first_update)
        self.assertFalse(paused.terminal)

        playing = paused.transition(Event.RESUME)
        for update in self.updates[1:]:
            playing = playing.transition(Event.RECORD, sequence=update["sequence"])
        self.assertEqual(playing.status, Status.RUNNING)
        self.assertEqual(playing.sequence, self.final_sequence)

        completed = playing.transition(Event.FINISH)
        self.assertEqual(completed.status, Status.COMPLETED)
        self.assertEqual(completed.sequence, self.final_sequence)
        self.assertTrue(completed.terminal)
        self.assertEqual(running.sequence, self.initial_sequence)
        self.assertEqual(self.ready.status, Status.READY)

    def test_repeated_control_events_are_no_ops(self):
        state = self.ready
        for event in (Event.START, Event.PAUSE, Event.RESUME):
            state = state.transition(event)
            with self.subTest(event=event):
                self.assertIs(state.transition(event), state)

    def test_repeated_records_are_no_ops_before_and_after_pause(self):
        self.assertIs(self.ready.transition(Event.RECORD, sequence=self.initial_sequence), self.ready)
        state = self.ready.transition(Event.START).transition(Event.RECORD, sequence=self.first_update)
        self.assertIs(state.transition(Event.RECORD, sequence=self.first_update), state)
        paused = state.transition(Event.PAUSE)
        for sequence in (self.initial_sequence, self.first_update):
            with self.subTest(sequence=sequence):
                self.assertIs(paused.transition(Event.RECORD, sequence=sequence), paused)

    def test_gap_is_rejected_and_can_be_retried_in_recorded_order(self):
        state = self.ready.transition(Event.START)
        second_update = self.updates[1]["sequence"]
        self.assert_rejected(state, Error.OUT_OF_ORDER, Event.RECORD, sequence=second_update)
        first = state.transition(Event.RECORD, sequence=self.first_update)
        second = first.transition(Event.RECORD, sequence=second_update)
        self.assertEqual(second.sequence, second_update)
        self.assertIs(second.transition(Event.RECORD, sequence=self.first_update), second)

    def test_fresh_events_in_wrong_lifecycle_state_are_rejected(self):
        paused = self.ready.transition(Event.START).transition(Event.PAUSE)
        for state, events in (
            (self.ready, (Event.PAUSE, Event.RESUME, Event.RECORD, Event.FINISH)),
            (paused, (Event.START, Event.RECORD, Event.FINISH)),
        ):
            for event in events:
                with self.subTest(status=state.status, event=event):
                    kwargs = {"sequence": self.first_update} if event is Event.RECORD else {}
                    self.assert_rejected(state, Error.INVALID_TRANSITION, event, **kwargs)

    def test_missing_records_and_early_end_are_errors_but_null_measurements_are_allowed(self):
        self.assertTrue(any(vehicle["observed_at"] is None for vehicle in self.snapshot["vehicles"]))
        self.assertIsNone(self.updates[0]["vehicle"]["heading_deg"])
        state = self.ready.transition(Event.START)
        self.assert_rejected(state, Error.MISSING_DATA, Event.RECORD)
        state = state.transition(Event.RECORD, sequence=self.first_update)
        self.assert_rejected(state, Error.INCOMPLETE_RECORDING, Event.FINISH)

    def test_recording_bounds_require_valid_sequence_numbers(self):
        for first, last, code in (
            (None, self.final_sequence, Error.MISSING_DATA),
            (self.initial_sequence, None, Error.MISSING_DATA),
            (True, self.final_sequence, Error.INVALID_SEQUENCE),
            (-1, self.final_sequence, Error.INVALID_SEQUENCE),
            (self.initial_sequence, float(self.final_sequence), Error.INVALID_SEQUENCE),
            (self.final_sequence, self.initial_sequence, Error.INVALID_SEQUENCE),
        ):
            with self.subTest(first=first, last=last):
                with self.assertRaises(PlaybackError) as raised:
                    PlaybackState.from_recording(first, last)
                self.assertIs(raised.exception.code, code)

    def test_invalid_or_unexpected_record_numbers_are_rejected(self):
        state = self.ready.transition(Event.START)
        for sequence in (False, -1, float(self.first_update), str(self.first_update)):
            with self.subTest(sequence=sequence):
                self.assert_rejected(state, Error.INVALID_SEQUENCE, Event.RECORD, sequence=sequence)
        for sequence in (self.initial_sequence - 1, self.final_sequence + 1):
            with self.subTest(sequence=sequence):
                self.assert_rejected(state, Error.OUTSIDE_RECORDING, Event.RECORD, sequence=sequence)
        self.assert_rejected(state, Error.UNEXPECTED_SEQUENCE, Event.PAUSE, sequence=self.first_update)

    def test_snapshot_only_recording_can_finish(self):
        snapshot = json.loads(EMPTY_SNAPSHOT.read_text(encoding="utf-8"))
        sequence = snapshot["sequence"]
        self.assertEqual(snapshot["vehicles"], [])
        snapshot_only = PlaybackState.from_recording(sequence, sequence)
        completed = snapshot_only.transition(Event.START).transition(Event.FINISH)
        self.assertEqual(completed.status, Status.COMPLETED)
        self.assertEqual(completed.sequence, sequence)

    def test_cancel_and_fail_are_available_in_each_active_state(self):
        running = self.ready.transition(Event.START)
        paused = running.transition(Event.PAUSE)
        for state in (self.ready, running, paused):
            for event, expected in ((Event.CANCEL, Status.CANCELLED), (Event.FAIL, Status.FAILED)):
                with self.subTest(status=state.status, event=event):
                    terminal = state.transition(event)
                    self.assertEqual(terminal.status, expected)
                    self.assertEqual(terminal.sequence, state.sequence)
                    self.assertTrue(terminal.terminal)

    def test_terminal_states_accept_repeats_and_reject_other_changes(self):
        running = self.ready.transition(Event.START)
        played = running
        for update in self.updates:
            played = played.transition(Event.RECORD, sequence=update["sequence"])

        for source, event in ((played, Event.FINISH), (running, Event.CANCEL), (running, Event.FAIL)):
            state = source.transition(event)
            with self.subTest(terminal=state.status):
                self.assertIs(state.transition(event), state)
                self.assertIs(state.transition(Event.RECORD, sequence=source.sequence), state)
                for other in set(Event) - {event, Event.RECORD}:
                    self.assert_rejected(state, Error.TERMINAL_STATE, other)
                if source is running:
                    self.assert_rejected(state, Error.TERMINAL_STATE, Event.RECORD, sequence=self.first_update)

    def test_direct_construction_cannot_bypass_recording_invariants(self):
        for args, code in (
            ((2, 1, 2, Status.READY), Error.INVALID_SEQUENCE),
            ((1, 2, True, Status.RUNNING), Error.INVALID_SEQUENCE),
            ((1, 2, 3, Status.PAUSED), Error.OUTSIDE_RECORDING),
            ((1, 2, 1, "READY"), Error.INVALID_TRANSITION),
            ((1, 2, 2, Status.READY), Error.INVALID_TRANSITION),
            ((1, 2, 1, Status.COMPLETED), Error.INCOMPLETE_RECORDING),
        ):
            with self.subTest(args=args), self.assertRaises(PlaybackError) as raised:
                PlaybackState(*args)
            self.assertIs(raised.exception.code, code)

    def test_malformed_events_are_rejected_without_advancing(self):
        cancelled = self.ready.transition(Event.CANCEL)
        for event in (None, "START", [], {}):
            with self.subTest(event=event):
                self.assert_rejected(self.ready, Error.INVALID_TRANSITION, event)
                self.assert_rejected(cancelled, Error.TERMINAL_STATE, event)

    def assert_rejected(self, state, code, event, **kwargs):
        before = (state.sequence, state.status)
        with self.assertRaises(PlaybackError) as raised:
            state.transition(event, **kwargs)
        self.assertIs(raised.exception.code, code)
        self.assertEqual((state.sequence, state.status), before)
