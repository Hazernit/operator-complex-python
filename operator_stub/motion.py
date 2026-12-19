"""Разные ограниченные динамические модели для учебной 2D-среды.

Параметры выбраны для наблюдаемого поведения, не идентифицированы на роботах.
БЭК здесь — одновинтовой корпус с рулём; катамаран с раздельными движителями
может разворачиваться на месте и потребует другой модели. Высота БПЛА — отдельная
ось: она задаёт фазы полёта и не меняет 2D-геометрию препятствий.
"""

from __future__ import annotations

from copy import deepcopy
import math

from .models import (
    FLIGHT_FLYING, FLIGHT_GROUND, FLIGHT_LANDING, FLIGHT_RETURN, FLIGHT_TAKEOFF,
    Point, Pose,
)
from .world import HEIGHT, WIDTH, is_free


def approach(value: float, target: float, max_delta: float) -> float:
    return value + max(-max_delta, min(max_delta, target - value))


class MotionModel:
    INTEGRATION_STEP = 0.01
    # Same thresholds as the operator's battery warnings: return, then land in place.
    LOW_BATTERY = 20.0
    CRITICAL_BATTERY = 10.0

    def __init__(self, kind: str, initial_pose: Pose, battery: float | None = None):
        self.kind = kind
        self.pose = deepcopy(initial_pose)
        self.max_speed = {"БПЛА": 6.0, "БЭК": 4.0}.get(kind, 3.0)
        self.max_yaw_rate = {"БПЛА": 90.0, "БЭК": 20.0}.get(kind, 90.0)
        self.radius = {"БПЛА": 0.5, "БЭК": 1.0}.get(kind, 0.55)
        self.forward_speed = self.yaw_rate_deg_s = 0.0
        self.vx = self.vy = 0.0
        self.distance_travelled = 0.0
        self.collision = False
        self.flight = FLIGHT_GROUND if kind == "БПЛА" else None
        self.altitude = self.target_altitude = self.vertical_speed = 0.0
        self.battery = battery if self.flight else None
        self.home = Point(initial_pose.x, initial_pose.y)
        self.failsafe = None

    @property
    def speed(self) -> float:
        return math.hypot(self.vx, self.vy)

    @property
    def airborne(self) -> bool:
        return self.flight not in (None, FLIGHT_GROUND)

    def halt(self) -> None:
        self._brake()
        if self.airborne:
            # STOP for a multicopter is a hover: it cancels takeoff, landing and return.
            self.vertical_speed = 0.0
            self.target_altitude = self.altitude
            self.flight = FLIGHT_FLYING
            self.failsafe = None

    def _brake(self) -> None:
        self.forward_speed = self.yaw_rate_deg_s = self.vx = self.vy = 0.0

    def takeoff(self, altitude: float) -> None:
        self.home = Point(self.pose.x, self.pose.y)
        self.target_altitude = altitude
        self.flight = FLIGHT_TAKEOFF
        self.failsafe = None

    def land(self) -> None:
        self.flight = FLIGHT_LANDING
        self.failsafe = None

    def return_home(self, reason: str) -> None:
        """Бортовая защита: возврат к точке взлёта и посадка без команд оператора."""
        self.flight = FLIGHT_RETURN
        self.failsafe = reason

    def step(self, forward: float, turn: float, dt: float) -> None:
        if dt <= 0:
            return
        steps = max(1, math.ceil(dt / self.INTEGRATION_STEP - 1e-10))
        step = dt / steps
        self.collision = False
        for _ in range(steps):
            self._integrate(forward, turn, step)
            if self.collision:
                break

    def _fly(self, forward: float, turn: float, dt: float) -> tuple[float, float]:
        """Высота, заряд и фазы полёта; возвращает ввод, который аппарат исполняет."""
        if self.flight == FLIGHT_GROUND:
            return 0.0, 0.0
        if self.battery is not None:
            before = self.battery
            # %/s while airborne: a full charge lasts about eight minutes.
            self.battery = max(0.0, before - 0.2 * dt)
            if self.flight != FLIGHT_LANDING:
                if self.battery <= self.CRITICAL_BATTERY:
                    self.flight, self.failsafe = FLIGHT_LANDING, "критический заряд"
                elif before > self.LOW_BATTERY >= self.battery:
                    self.return_home("низкий заряд")
        target = 0.0 if self.flight == FLIGHT_LANDING else self.target_altitude
        # Proportional climb command: at these limits it settles without overshoot.
        climb = max(-1.5, min(2.0, (target - self.altitude) * 1.5))
        self.vertical_speed = approach(self.vertical_speed, climb, 3.0 * dt)
        self.altitude = max(0.0, self.altitude + self.vertical_speed * dt)
        if self.flight == FLIGHT_LANDING and self.altitude < 0.05:
            self.altitude = self.vertical_speed = 0.0
            self.flight = FLIGHT_GROUND
            self._brake()
        elif self.flight == FLIGHT_TAKEOFF and self.target_altitude - self.altitude < 0.1:
            self.flight = FLIGHT_FLYING
        elif self.flight == FLIGHT_RETURN:
            distance = math.hypot(self.home.x - self.pose.x, self.home.y - self.pose.y)
            if distance >= 0.4:
                return min(0.65, distance / 5.0), 0.0
            self._brake()
            self.flight = FLIGHT_LANDING
        return (forward, turn) if self.flight == FLIGHT_FLYING else (0.0, 0.0)

    def _integrate(self, forward: float, turn: float, dt: float) -> None:
        if self.flight:
            forward, turn = self._fly(forward, turn, dt)
        old_heading = self.pose.heading
        if self.kind == "БЭК":
            target_speed = forward * (self.max_speed if forward >= 0 else 2.0)
            acceleration = 0.55 if abs(target_speed) > abs(self.forward_speed) else 0.35
            self.forward_speed = approach(self.forward_speed, target_speed, acceleration * dt)
            # Reduced first-order Nomoto: T*r_dot + r = K*delta. A rudder
            # has no authority in still water, and reverses yaw effect in astern.
            authority = min(1.0, abs(self.forward_speed) / 2.0)
            direction = 1.0 if self.forward_speed >= 0 else -1.0
            target_yaw = turn * self.max_yaw_rate * authority * direction
            tau = 1.6 if turn else 2.8
            filtered = self.yaw_rate_deg_s + (target_yaw - self.yaw_rate_deg_s) * (-math.expm1(-dt / tau))
            self.yaw_rate_deg_s = approach(self.yaw_rate_deg_s, filtered, 12.0 * dt)
        else:
            angular_acceleration = 120.0 if self.kind == "БПЛА" else 180.0
            self.yaw_rate_deg_s = approach(self.yaw_rate_deg_s, turn * self.max_yaw_rate,
                                          angular_acceleration * dt)
            if self.kind != "БПЛА":
                target_speed = forward * self.max_speed
                acceleration = 1.5 if abs(target_speed) > abs(self.forward_speed) else 2.5
                self.forward_speed = approach(self.forward_speed, target_speed, acceleration * dt)
        self.pose.heading = (old_heading + self.yaw_rate_deg_s * dt) % 360.0
        angle = math.radians(old_heading + self.yaw_rate_deg_s * dt * 0.5)
        if self.flight == FLIGHT_RETURN:
            # A multicopter flies home sideways or tail first instead of yawing first.
            angle = math.atan2(self.home.y - self.pose.y, self.home.x - self.pose.x)
        if self.kind == "БПЛА":
            # Velocity vector lives in world coordinates: rotating yaw cannot
            # instantly rotate the craft's momentum.
            target_vx = forward * self.max_speed * math.cos(angle)
            target_vy = forward * self.max_speed * math.sin(angle)
            delta_x, delta_y = target_vx - self.vx, target_vy - self.vy
            delta = math.hypot(delta_x, delta_y)
            factor = min(1.0, 2.0 * dt / delta) if delta else 0.0
            self.vx += delta_x * factor
            self.vy += delta_y * factor
        else:
            self.vx = self.forward_speed * math.cos(angle)
            self.vy = self.forward_speed * math.sin(angle)
        x = self.pose.x + self.vx * dt
        y = self.pose.y + self.vy * dt
        if not is_free(x, y, self.radius):
            # Collision is a simulator interlock, not an autonomous planner.
            self.collision = True
            self._brake()
            if self.flight == FLIGHT_RETURN:
                self.flight = FLIGHT_LANDING
            return
        self.distance_travelled += math.hypot(x - self.pose.x, y - self.pose.y)
        self.pose.x, self.pose.y = x, y
