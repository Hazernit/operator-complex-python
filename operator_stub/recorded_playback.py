"""State transitions for the offline playback of one prepared recording."""

from dataclasses import dataclass, replace
from enum import Enum


class PlaybackStatus(Enum):
    READY = "READY"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class PlaybackEvent(Enum):
    START = "START"
    PAUSE = "PAUSE"
    RESUME = "RESUME"
    RECORD = "RECORD"
    FINISH = "FINISH"
    FAIL = "FAIL"
    CANCEL = "CANCEL"


class PlaybackErrorCode(Enum):
    MISSING_DATA = "MISSING_DATA"
    INVALID_SEQUENCE = "INVALID_SEQUENCE"
    UNEXPECTED_SEQUENCE = "UNEXPECTED_SEQUENCE"
    OUTSIDE_RECORDING = "OUTSIDE_RECORDING"
    OUT_OF_ORDER = "OUT_OF_ORDER"
    INCOMPLETE_RECORDING = "INCOMPLETE_RECORDING"
    INVALID_TRANSITION = "INVALID_TRANSITION"
    TERMINAL_STATE = "TERMINAL_STATE"


class PlaybackError(ValueError):
    def __init__(self, code: PlaybackErrorCode):
        super().__init__(code.value)
        self.code = code


_TERMINAL_STATUSES = frozenset({
    PlaybackStatus.COMPLETED, PlaybackStatus.FAILED, PlaybackStatus.CANCELLED,
})
_ACTIVE_STATUSES = (PlaybackStatus.READY, PlaybackStatus.RUNNING, PlaybackStatus.PAUSED)
_CONTROL_TRANSITIONS = {
    PlaybackEvent.START: {
        PlaybackStatus.READY: PlaybackStatus.RUNNING,
        PlaybackStatus.RUNNING: PlaybackStatus.RUNNING,
    },
    PlaybackEvent.PAUSE: {
        PlaybackStatus.RUNNING: PlaybackStatus.PAUSED,
        PlaybackStatus.PAUSED: PlaybackStatus.PAUSED,
    },
    PlaybackEvent.RESUME: {
        PlaybackStatus.PAUSED: PlaybackStatus.RUNNING,
        PlaybackStatus.RUNNING: PlaybackStatus.RUNNING,
    },
    PlaybackEvent.FINISH: {
        PlaybackStatus.RUNNING: PlaybackStatus.COMPLETED,
        PlaybackStatus.COMPLETED: PlaybackStatus.COMPLETED,
    },
    PlaybackEvent.FAIL: dict.fromkeys(
        (*_ACTIVE_STATUSES, PlaybackStatus.FAILED), PlaybackStatus.FAILED,
    ),
    PlaybackEvent.CANCEL: dict.fromkeys(
        (*_ACTIVE_STATUSES, PlaybackStatus.CANCELLED), PlaybackStatus.CANCELLED,
    ),
}


def _require_sequence(sequence: int | None) -> int:
    if sequence is None:
        raise PlaybackError(PlaybackErrorCode.MISSING_DATA)
    if type(sequence) is not int or sequence < 0:
        raise PlaybackError(PlaybackErrorCode.INVALID_SEQUENCE)
    return sequence


@dataclass(frozen=True)
class PlaybackState:
    """Immutable cursor and lifecycle, initialized with from_recording()."""

    first_sequence: int
    final_sequence: int
    sequence: int
    status: PlaybackStatus

    def __post_init__(self):
        first = _require_sequence(self.first_sequence)
        final = _require_sequence(self.final_sequence)
        current = _require_sequence(self.sequence)
        if final < first:
            raise PlaybackError(PlaybackErrorCode.INVALID_SEQUENCE)
        if not first <= current <= final:
            raise PlaybackError(PlaybackErrorCode.OUTSIDE_RECORDING)
        if not isinstance(self.status, PlaybackStatus) or (self.status is PlaybackStatus.READY and current != first):
            raise PlaybackError(PlaybackErrorCode.INVALID_TRANSITION)
        if self.status is PlaybackStatus.COMPLETED and current != final:
            raise PlaybackError(PlaybackErrorCode.INCOMPLETE_RECORDING)

    @classmethod
    def from_recording(cls, first_sequence: int | None, final_sequence: int | None) -> "PlaybackState":
        """Start at the initial snapshot with the last sequence known in advance."""
        first = _require_sequence(first_sequence)
        return cls(first, _require_sequence(final_sequence), first, PlaybackStatus.READY)

    @property
    def terminal(self) -> bool:
        return self.status in _TERMINAL_STATUSES

    def transition(self, event: PlaybackEvent, *, sequence: int | None = None) -> "PlaybackState":
        """Apply one event, returning the same instance for an accepted repeat."""
        if event is PlaybackEvent.RECORD:
            return self._accept_record(_require_sequence(sequence))
        if sequence is not None:
            raise PlaybackError(PlaybackErrorCode.UNEXPECTED_SEQUENCE)

        transitions = _CONTROL_TRANSITIONS.get(event) if isinstance(event, PlaybackEvent) else None
        target = transitions.get(self.status) if transitions else None
        if target is self.status:
            return self
        if target is None:
            raise PlaybackError(
                PlaybackErrorCode.TERMINAL_STATE if self.terminal else PlaybackErrorCode.INVALID_TRANSITION
            )
        if event is PlaybackEvent.FINISH and self.sequence != self.final_sequence:
            raise PlaybackError(PlaybackErrorCode.INCOMPLETE_RECORDING)
        return replace(self, status=target)

    def _accept_record(self, sequence: int) -> "PlaybackState":
        if not self.first_sequence <= sequence <= self.final_sequence:
            raise PlaybackError(PlaybackErrorCode.OUTSIDE_RECORDING)
        if sequence <= self.sequence:
            return self
        if self.terminal:
            raise PlaybackError(PlaybackErrorCode.TERMINAL_STATE)
        if self.status is not PlaybackStatus.RUNNING:
            raise PlaybackError(PlaybackErrorCode.INVALID_TRANSITION)
        if sequence != self.sequence + 1:
            raise PlaybackError(PlaybackErrorCode.OUT_OF_ORDER)
        return replace(self, sequence=sequence)
