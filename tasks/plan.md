# Group appointment management permissions

## Product scope

A director can grant or revoke group appointment management permission for a current member with the `profesional` role. The permission applies to that membership. A professional in two groups can be enabled in either group independently.

A granted professional can create a single appointment or a batch within one group. The standard group calendar, FKT, and RPG offer regular batches. Rehabilitación offers annual batches, where a professional can configure several schedule lines for the same group. Each annual batch must target exactly one authorized group, even when the professional has grants in several groups.

A granted professional can edit, cancel, or record attendance for appointments in the authorized group regardless of who created them. A rehabilitation cancellation applies the existing rule for later appointments for the same patient and group. Calling follows its group membership rule. The existing scheduling roles (`director`, `administrativo`, `area`) can manage group appointments through their existing role permissions, including annual batches across multiple groups.

## Current behavior

- `grupos_routes.py` already restricts membership management to `director`. Its group update route can replace all membership rows, which would reset a permission stored on those rows unless it preserves retained members.
- `turnos_routes.py` uses `ROLES_TURNOS_GRUPALES` for several operations. Its creation route accepts `simple`, `tanda`, the legacy `en_tanda` flag, and `tanda_anual`. The annual request can target several rehabilitation groups.
- `CalendarioGrupo.vue` and `AgendaBloquesGrupales.vue` gate creation by role today. Both can use the existing patient search, which includes `profesional` among its allowed roles. `AgendaBloquesGrupales.vue` is shared by Rehabilitación, FKT, and RPG.

## Design

### Persist the permission on the membership

Add `grupo_miembros.puede_gestionar_turnos` as a non-null boolean with default false in `db/init.sql` and a new migration under `db/migrations/`. The existing unique key on `(grupo_id, usuario_id)` provides the permission's scope. Default existing and new memberships to false. In the bulk update, apply additions and removals in one transaction and retain the rows for members who remain. Removing a member removes their grant. Adding them back starts at false.

Account deactivation clears the professional's group grants in the same transaction as setting the account inactive and preserves the membership rows. Account reactivation restores sign-in eligibility only. Each group grant requires a new director action. Serialize grant changes with account deactivation by checking eligibility under a lock on the target account before updating its membership.

### Expose the permission through the groups API

- Add `PATCH /api/grupos/<grupo_id>/miembros/<usuario_id>` with a required JSON boolean `puede_gestionar_turnos`. Require a session and the `director` role. Enable only for active members whose role is `profesional`. Allow revocation on an existing membership even if the account is inactive or its role has since changed.
- Return the saved boolean on success, including repeated requests for that value. Use the existing JSON error convention with 400 for invalid input or an ineligible enable, 401 without a session, 403 for other roles, and 404 if the membership is missing. Changes to membership and changes to the grant use their respective endpoints.
- Add the stored flag to the membership list for directors. Add an effective `puede_gestionar_turnos_grupales` boolean for the signed-in viewer to the group list, group detail, and the FKT/RPG responses. Keep this evaluation consistent across all group reads, including the fixed-group creation path. Fetch the current professional's permissions for a list in a set-based query.

### Authorize creation, edits, cancellations, and attendance

Keep the existing endpoint contracts. Resolve access for each operation from the session user, the operation's target group, and the membership grant. For a professional:

- For `simple` and `tanda` (including the legacy `en_tanda` flag), authorize the request's validated `grupo_id`.
- For `tanda_anual`, validate the group IDs from every line and require one distinct group across the entire request. The group must also satisfy the existing rehabilitation requirement. Validate authorization before inserting any appointment.
- In both creation paths, resolve the grant using the session user's ID and the validated group ID. Lock the membership row on the same connection and transaction that inserts the appointments so revocation and removal serialize with creation. Return 403 for a missing grant or a multi-group annual batch, with zero appointments created. Reuse the existing batch validation, transaction behavior, and signed-in user attribution in `turnos_grupales.creado_por`.

- For edit, cancellation preview, and cancellation, resolve the group from the persisted appointment. Authorize against that membership, including before returning a cancellation preview. Recheck under the same transaction as the write. Apply the existing same-patient, same-group cancellation rule and constrain confirmed IDs to that set.
- For delegated edits, keep the appointment in its current group and patient. The current calendar forms edit schedule, reason, and notes. Validate the same boundary in the API when the payload includes identifiers.
- Expose the viewer's effective group capability on relevant group reads and use it for each group appointment's existing `editable` field. Include the effective capability in the group-appointment results used by the patient history, personal agenda, and dashboard so their existing actions reflect the same authorization.
- For attendance, authorize against the appointment's stored group in both the group-specific route and the legacy route when it resolves a group appointment. Use one policy for those group writes and retain the legacy route's current individual-appointment precedence and individual ownership check. Keep the existing attendance states and effects.

### Connect the existing screens

Put the permission control in the existing members dialog in `GruposProfesionales.vue`. Use the returned state after a successful update and preserve the displayed value on failure. In the calendars, use the group capability for creation and the appointment capability for edit, cancellation, and attendance. Apply the same attendance capability to group actions in the patient history, personal agenda, and dashboard. Keep the existing visibility of appointment lists. Update the group rows in the patient appointment history to use the group authorization and its cancellation confirmation. In Rehabilitación, restrict the creation form's group choices to authorized groups. For a professional's annual batch, show one group selector for the whole form and use that group for every schedule line in the preview and request. FKT, RPG, and the standard calendar use the capability for their own group and offer single creation and regular batches. Show the server's error and refresh permissions when an operation is denied after revocation.

## Delivery

Follow the ordered tasks in [todo.md](todo.md). Deploy the additive migration with the existing Flask migration runner before the API uses the field. Validate a fresh database and an upgrade with existing memberships. A backend rollback can leave the additive column in place so grants remain available if the feature is redeployed.
