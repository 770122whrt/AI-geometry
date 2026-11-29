# Repair 05: Multi-branch placement comparison and feasible-margin repair planning

Use this playbook for Task 05 multi-position comparison, optimal selection, and geometric repair verification.

## 1. Non-Destructive Branch Comparison
1. Never mutate `main` directly. Use `fork_and_place(branch_id, u_m, v_m)` to fork an isolated branch from `main` for each candidate position (e.g. `pos1`, `pos2`, `pos3`) and place the furniture footprint center at `(u_m, v_m)` with its base resting on the floor (`h=0`) and orientation unchanged.
2. Run `check_branch_rules(branch_id, min_door_clearance_m=...)` on every branch with the requested threshold (standard `1.00 m` or variant such as `1.30 m`).
3. Among positions where **all rules pass**, pick the optimal one with the **smallest displacement** from the original position.

## 2. Feasible-Margin Repair Planning
For every failing position:
1. Call `query_feasible_margins(branch_id, min_door_clearance_m=...)` **before** attempting any move.
2. Inspect the 4 cardinal room margins (`right_u`, `left_u`, `inward_v`, `front_v`), `feasible_area_m2`, and pre-verified `candidates`.
3. **Narrow-room adaptation**: Do NOT blindly hardcode a rightward (`+u`) shift. When `right_u` margin is smaller than the shift needed to clear the door (e.g., `net_width = 1.20 m`, where shifting right exits the floor / penetrates the right wall), select a verified feasible direction with sufficient travel — such as **inward (`+v`)** (or `diagonal` if all cardinal moves are blocked).
4. Use `fork_and_translate(source_branch, new_branch, du_m, dv_m)` to fork a **new repair branch** from the failing branch so the original branch stays untouched, apply the chosen translation, and re-run `check_branch_rules(new_branch, min_door_clearance_m=...)` to confirm all 4 rules pass. Optionally call `check_collision_free_path` to verify a swept collision-free path.
5. If `status == "infeasible"` (no feasible placement exists), report no solution clearly with the measured margins instead of forcing an invalid move.
