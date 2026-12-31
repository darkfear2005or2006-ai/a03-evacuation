# Campus Map Legend (Streamlit UI)

Starter document contributed by **Malik Umar Awan (F2024376083)**. Colours and symbols match
`src/a03_evacuation/ui/app.py` exactly.

## Locations (nodes)
| Symbol | Colour | Meaning |
|---|---|---|
| Star (large) | Teal `#2a9d8f` | Exit (number in label = safe exit capacity) |
| Square | Navy `#1d3557` | Room / building |
| Diamond | Sand `#e9c46a` | Stairwell (mobility-impaired agents never use these) |
| Circle (small) | Slate `#64748b` | Corridor hub |
| Circle | Steel blue `#457b9d` | Courtyard / outdoor path |

## Corridors (edges)
| Line | Colour | Meaning |
|---|---|---|
| Thin solid | Grey `#94a3b8` | Open corridor |
| Solid | Blue `#3a86ff` | Active flow (agents moving through) |
| Thick solid | Purple `#7209b7` | Congested (load at or above capacity) |
| Thick dotted | Orange `#f77f00` | Smoke / high hazard risk |
| Thick dashed | Red `#e63946` | Blocked / fire (impassable) |

## Evacuees (agents)
| Symbol | Colour | Role |
|---|---|---|
| Circle | Amber `#ffb703` | Standard evacuee |
| Diamond | Cyan `#00b4d8` | Mobility-impaired (no stairs, 0.78x speed) |
| Square | Orange `#fb8500` | Slow walker (0.72x speed) |
| Star | Red `#d90429` | Fire warden (1.15x speed, 2-hop hazard sweep) |
| Circle | Green `#06d6a0` | Evacuated |
| X | Dark red `#9d0208` | Trapped (no safe path exists) |

## Heatmaps (Danger / Congestion views)
| Colour | Score | Meaning |
|---|---|---|
| Teal `#2a9d8f` | below 0.25 | Safe / free-flowing |
| Yellow `#fcbf49` | 0.25 to 0.5 | Elevated |
| Orange `#f77f00` | 0.5 to 0.8 | High |
| Red `#d00000` | 0.8 and above | Fire / blockage, or severely over capacity |

Danger = peak hazard intensity on the corridor (0 safe, 1 fire). Congestion = peak load / capacity ratio.
