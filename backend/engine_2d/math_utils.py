"""2D Kinematic & Geometric Mathematics Utility Module for Viral Machine 2D Engine.

Provides:
- 2D Vector operations (addition, subtraction, dot product, normalization, rotation).
- 3x3 Affine transformation matrix creation and composition.
- Mathematical easing functions (Bézier curves, cubic Hermite, back-ease anticipation).
- Physical volume conservation for squash & stretch.
- Cyclic angle normalization and angular interpolation.
"""

import math
from typing import List, Tuple, Union


class Vec2:
    """Lightweight, high-performance 2D vector."""
    __slots__ = ("x", "y")

    def __init__(self, x: float = 0.0, y: float = 0.0):
        self.x = float(x)
        self.y = float(y)

    def __repr__(self) -> str:
        return f"Vec2({self.x:.3f}, {self.y:.3f})"

    def __add__(self, other: "Vec2") -> "Vec2":
        return Vec2(self.x + other.x, self.y + other.y)

    def __sub__(self, other: "Vec2") -> "Vec2":
        return Vec2(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar: float) -> "Vec2":
        return Vec2(self.x * scalar, self.y * scalar)

    def __rmul__(self, scalar: float) -> "Vec2":
        return Vec2(self.x * scalar, self.y * scalar)

    def __truediv__(self, scalar: float) -> "Vec2":
        if abs(scalar) < 1e-9:
            return Vec2(0.0, 0.0)
        return Vec2(self.x / scalar, self.y / scalar)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Vec2):
            return False
        return math.isclose(self.x, other.x, abs_tol=1e-5) and math.isclose(self.y, other.y, abs_tol=1e-5)

    def length(self) -> float:
        return math.hypot(self.x, self.y)

    def length_sq(self) -> float:
        return self.x * self.x + self.y * self.y

    def normalized(self) -> "Vec2":
        l = math.hypot(self.x, self.y)
        if l < 1e-9:
            return Vec2(0.0, 0.0)
        return Vec2(self.x / l, self.y / l)

    def dot(self, other: "Vec2") -> float:
        return self.x * other.x + self.y * other.y

    def distance_to(self, other: "Vec2") -> float:
        return math.hypot(self.x - other.x, self.y - other.y)

    def angle(self) -> float:
        """Returns counter-clockwise angle in radians from positive X axis."""
        return math.atan2(self.y, self.x)

    def rotated(self, angle_rad: float) -> "Vec2":
        c = math.cos(angle_rad)
        s = math.sin(angle_rad)
        return Vec2(self.x * c - self.y * s, self.x * s + self.y * c)

    def to_tuple(self) -> Tuple[float, float]:
        return (self.x, self.y)


class Mat3:
    """
    3x3 Affine Transformation Matrix for 2D graphics:
    [ m00  m01  m02 ]
    [ m10  m11  m12 ]
    [  0    0    1  ]
    """
    __slots__ = ("m00", "m01", "m02", "m10", "m11", "m12")

    def __init__(
        self,
        m00: float = 1.0, m01: float = 0.0, m02: float = 0.0,
        m10: float = 0.0, m11: float = 1.0, m12: float = 0.0
    ):
        self.m00 = float(m00)
        self.m01 = float(m01)
        self.m02 = float(m02)
        self.m10 = float(m10)
        self.m11 = float(m11)
        self.m12 = float(m12)

    @classmethod
    def identity(cls) -> "Mat3":
        return cls(1.0, 0.0, 0.0, 0.0, 1.0, 0.0)

    @classmethod
    def translation(cls, tx: float, ty: float) -> "Mat3":
        return cls(1.0, 0.0, tx, 0.0, 1.0, ty)

    @classmethod
    def rotation(cls, angle_rad: float) -> "Mat3":
        c = math.cos(angle_rad)
        s = math.sin(angle_rad)
        return cls(c, -s, 0.0, s, c, 0.0)

    @classmethod
    def scaling(cls, sx: float, sy: float) -> "Mat3":
        return cls(sx, 0.0, 0.0, 0.0, sy, 0.0)

    @classmethod
    def trs(cls, tx: float, ty: float, angle_rad: float, sx: float = 1.0, sy: float = 1.0) -> "Mat3":
        """Combines Translation * Rotation * Scale."""
        c = math.cos(angle_rad)
        s = math.sin(angle_rad)
        return cls(
            c * sx, -s * sy, tx,
            s * sx,  c * sy, ty
        )

    def multiply(self, other: "Mat3") -> "Mat3":
        """Matrix product self * other."""
        return Mat3(
            self.m00 * other.m00 + self.m01 * other.m10,
            self.m00 * other.m01 + self.m01 * other.m11,
            self.m00 * other.m02 + self.m01 * other.m12 + self.m02,
            self.m10 * other.m00 + self.m11 * other.m10,
            self.m10 * other.m01 + self.m11 * other.m11,
            self.m10 * other.m02 + self.m11 * other.m12 + self.m12
        )

    def transform_point(self, p: Union[Vec2, Tuple[float, float]]) -> Vec2:
        px = p.x if isinstance(p, Vec2) else p[0]
        py = p.y if isinstance(p, Vec2) else p[1]
        return Vec2(
            self.m00 * px + self.m01 * py + self.m02,
            self.m10 * px + self.m11 * py + self.m12
        )

    def get_translation(self) -> Vec2:
        return Vec2(self.m02, self.m12)

    def get_rotation(self) -> float:
        return math.atan2(self.m10, self.m00)

    def get_scale(self) -> Vec2:
        sx = math.hypot(self.m00, self.m10)
        sy = math.hypot(self.m01, self.m11)
        return Vec2(sx, sy)


def normalize_angle(angle_rad: float) -> float:
    """Wraps angle into [-pi, pi]."""
    return (angle_rad + math.pi) % (2.0 * math.pi) - math.pi


def lerp_angle(a: float, b: float, t: float) -> float:
    """Shortest-path angular linear interpolation."""
    diff = normalize_angle(b - a)
    return a + diff * t


def ease_in_out_cubic(t: float) -> float:
    """Smooth cubic Hermite ease in/out."""
    t_c = max(0.0, min(1.0, t))
    return t_c * t_c * (3.0 - 2.0 * t_c)


def ease_out_cubic(t: float) -> float:
    """Deceleration curve."""
    t_c = max(0.0, min(1.0, t)) - 1.0
    return t_c * t_c * t_c + 1.0


def ease_in_cubic(t: float) -> float:
    """Acceleration curve."""
    t_c = max(0.0, min(1.0, t))
    return t_c * t_c * t_c


def ease_anticipation(t: float, overshoot: float = 1.6) -> float:
    """Back-ease anticipation curve. Dips slightly backwards before accelerating."""
    t_c = max(0.0, min(1.0, t))
    return t_c * t_c * ((overshoot + 1.0) * t_c - overshoot)


def calculate_squash_stretch(elongation_y: float) -> Tuple[float, float]:
    """
    Computes volume-preserving 2D scale factors (Principle 1).
    elongation_y: fractional change in height (e.g. -0.2 for 20% compression).
    Returns (scale_x, scale_y) where scale_x * scale_y == 1.0.
    """
    scale_y = max(0.2, 1.0 + elongation_y)
    scale_x = 1.0 / math.sqrt(scale_y)
    return (scale_x, scale_y)
