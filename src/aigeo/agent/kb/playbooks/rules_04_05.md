# Rules 04/05: Natural-language rule mapping, unit normalization, and tri-state checks

Use this playbook for Task 04 compliance checking and Task 05 rule verification (including paraphrased prompts).

## 1. Unit Normalization (Before Tool Calls)
All geometry tools accept **SI meters (`_m`) and degrees (`_deg`)**:
- `cm -> m`: divide by `100` (e.g. `100 cm -> 1.0 m`, `130 cm -> 1.3 m`).
- `mm -> m`: divide by `1000` (e.g. `1000 mm -> 1.0 m`, `995 mm -> 0.995 m`).
Never pass centimeters or millimeters directly into `_m` fields.

## 2. Mapping Natural-Language Rules to `check_rules`
Map every requirement in the prompt to its canonical rule name and parameter:
- Presence / count of furniture (e.g. "at least 1 chair/furniture") -> `furniture_count` (`min_furniture_count`).
- Stay inside room / floor area (e.g. "footprint fully inside floor") -> `footprint_in_floor`.
- Distance from doorway / entrance / threshold (e.g. "at least 100 cm / 1.30 m clearance from door") -> `door_clearance` (`min_door_clearance_m`).
- No wall collision / overlap / clipping -> `wall_penetration`.

## 3. Tri-State Reporting & Assumptions
- Every rule returns `pass`, `fail`, or `insufficient_info` with exact measured `value`, `threshold`, `margin`, and `offenders`.
- Exact boundary equality (`door_distance == min_door_clearance_m`) is **pass** (FAQ #8).
- If required geometry (floor, wall, door opening, or furniture) is missing, report `insufficient_info` and name what is missing.
- Include a short **Assumptions** list (coordinate frame axes, door threshold without deducting jambs, inclusive threshold) and cite every number with `[#call_id]`.
