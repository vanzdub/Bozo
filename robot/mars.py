"""Mars touches: sols, dust storms, and the slow signal to Earth.

Figures checked 2026-12-02 (see docs/DESIGN.md section 17 for sources):
  * a sol (mean Mars solar day) is 24 h 39 min 35.244 s (NASA GISS Mars24 notes);
    MSD 44796.0 is about 2000 January 6.0 (same source; Allison & McEwen 2000).
  * one-way light time Earth <-> Mars is about 4 to 24 minutes (ESA Mars Express blog);
    here it is computed from the two planets' positions.
  * solar conjunction comes about every two years, with a pause of roughly two
    weeks in commanding (JPL). The angle used below is an approximation.
  * dust storms can be local, regional, or grow to cover a quarter of the planet
    or more; the 2018 storm (tau about 10.8) cut Opportunity's solar power until
    it went silent (JPL). How often storms happen here is tuned for the story,
    not a measured rate.

Planet positions use the JPL "approximate positions of the planets" Keplerian
elements (valid 1800-2050), good to a fraction of a degree, which is plenty
for "about 12 minutes".
"""
import math

from . import config

SOL_SECONDS = 88775.244
SOL_RATIO = SOL_SECONDS / 86400.0       # 1.0274912...
TT_MINUS_UTC = 69.184                   # seconds (leap seconds since 2017 + 32.184)
LIGHT_KM_S = 299792.458
AU_KM = 149597870.7


# ---------------------------------------------------------------- sols
def msd(now):
    """Mars Sol Date for a Unix time."""
    jd_tt = now / 86400.0 + 2440587.5 + TT_MINUS_UTC / 86400.0
    return (jd_tt - 2451549.5) / SOL_RATIO + 44796.0 - 0.0009626


def mars_hour(now, lon_east=None):
    """Local mean solar time at Bozo's spot, in Mars hours (0..24)."""
    lon = config.MARS_LONGITUDE_EAST if lon_east is None else lon_east
    mtc = 24.0 * (msd(now) % 1.0)
    return (mtc + lon / 15.0) % 24.0


def local_sol(now, lon_east=None):
    lon = config.MARS_LONGITUDE_EAST if lon_east is None else lon_east
    return int(math.floor(msd(now) + lon / 360.0))


def sols_between(t0, t1):
    return local_sol(t1) - local_sol(t0)


# ---------------------------------------------------------------- planets
# (a AU, e, I deg, L deg, long. perihelion deg, long. node deg) at J2000 and per century
ELEMENTS = {
    "earth": ((1.00000261, 0.01671123, -0.00001531, 100.46457166, 102.93768193, 0.0),
              (0.00000562, -0.00004392, -0.01294668, 35999.37244981, 0.32327364, 0.0)),
    "mars": ((1.52371034, 0.09339410, 1.84969142, -4.55343205, -23.94362959, 49.55953891),
             (0.00001847, 0.00007882, -0.00813131, 19140.30268499, 0.44441088, -0.29257343)),
}


def heliocentric(planet, now):
    """Ecliptic x, y, z in AU."""
    T = ((now / 86400.0 + 2440587.5) - 2451545.0) / 36525.0
    base, rate = ELEMENTS[planet]
    a, e, inc, L, wbar, node = (b + r * T for b, r in zip(base, rate))
    w = wbar - node
    M = math.radians((L - wbar + 180) % 360 - 180)
    E = M + e * math.sin(M)
    for _ in range(8):
        E -= (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
    xp, yp = a * (math.cos(E) - e), a * math.sqrt(1 - e * e) * math.sin(E)
    w, node, inc = math.radians(w), math.radians(node), math.radians(inc)
    cw, sw, cn, sn, ci, si = math.cos(w), math.sin(w), math.cos(node), math.sin(node), math.cos(inc), math.sin(inc)
    x = (cw * cn - sw * sn * ci) * xp + (-sw * cn - cw * sn * ci) * yp
    y = (cw * sn + sw * cn * ci) * xp + (-sw * sn + cw * cn * ci) * yp
    z = (sw * si) * xp + (cw * si) * yp
    return x, y, z


def earth_mars(now):
    """Distance (km), one-way light time (minutes), and the Sun-Earth-Mars angle (degrees)."""
    ex, ey, ez = heliocentric("earth", now)
    mx, my, mz = heliocentric("mars", now)
    dx, dy, dz = mx - ex, my - ey, mz - ez
    d = math.sqrt(dx * dx + dy * dy + dz * dz)
    # angle at Earth between the Sun (at -earth) and Mars
    es = math.sqrt(ex * ex + ey * ey + ez * ez)
    cosang = (-ex * dx - ey * dy - ez * dz) / (es * d)
    elong = math.degrees(math.acos(max(-1.0, min(1.0, cosang))))
    km = d * AU_KM
    return {"km": km, "minutes": km / LIGHT_KM_S / 60.0, "sun_angle": elong,
            "conjunction": elong < config.CONJUNCTION_DEG}


# ---------------------------------------------------------------- seasons
MY1_START = -463622400       # 1955-04-11 00:00 UTC: Ls 0 of Mars Year 1 (the Clancy et al. 2000 count)
MARS_YEAR_DAYS = 686.973


def solar_longitude(now):
    """Ls in degrees (0 = northern spring equinox), from Allison & McEwen (2000) as used by Mars24.
    Checked: Ls 0 on 2022-12-26 and 2024-11-12 (start of Mars Years 37 and 38)."""
    dt = now / 86400.0 + 2440587.5 + TT_MINUS_UTC / 86400.0 - 2451545.0
    m = math.radians((19.3871 + 0.52402073 * dt) % 360)
    alpha = 270.3871 + 0.524038496 * dt
    eq = ((10.691 + 3.0e-7 * dt) * math.sin(m) + 0.623 * math.sin(2 * m) + 0.050 * math.sin(3 * m)
          + 0.005 * math.sin(4 * m) + 0.0005 * math.sin(5 * m))
    return (alpha + eq) % 360


def mars_year(now):
    ls = solar_longitude(now)
    years = (now - MY1_START) / 86400.0 / MARS_YEAR_DAYS - ls / 360.0
    return 1 + int(round(years))


# ---------------------------------------------------------------- dust storms
def solar_factor(storm):
    """How much of the usual sunlight reaches his panel."""
    if not storm:
        return 1.0
    return max(config.STORM_MIN_SOLAR, 1.0 - storm["strength"])


def maybe_storm(rng, minutes, season_mult=1.0):
    """Start a storm? Returns (kind, strength, duration_minutes) or None. Storms are likelier in dust season."""
    for kind, (every_days, days, strength) in config.STORMS.items():
        if rng.random() < minutes * season_mult / (every_days * 1440.0):
            return kind, rng.uniform(*strength), int(rng.uniform(*days) * 1440)
    return None


STORM_THOUGHTS = [
    "the sky went brown. my panel can barely see the sun.",
    "dust everywhere. it gets into my joints.",
    "a dust storm. I'll save my power and wait.",
    "I can't see the dunes. I can't see anything.",
]
