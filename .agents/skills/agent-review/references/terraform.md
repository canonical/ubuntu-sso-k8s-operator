# Terraform Review Reference

Use this lens when reviewing `*.tf`, `*.tfvars`, `.terraform.lock.hcl`, or
`terraform/` changes. Read `.terraform-docs.yaml` and module READMEs if present.

## State Safety and Blast Radius

- Watch for destructive state changes: renaming resources or modules without
  `moved` blocks, shifting `for_each` keys or `count` indexes on stateful
  resources, or weakening `lifecycle` guards (`prevent_destroy`,
  `create_before_destroy`, `ignore_changes`).
- Flag changes that trigger `ForceNew` replacement on stateful infrastructure
  (databases, ingress, DNS, Juju models/apps, IAM identities, storage) when an
  in-place change or `moved` block was meant.
- Check cross-module outputs and `terraform_remote_state` lookups for brittle
  assumptions around `null` or empty collections.

## Security and Least Privilege

- Flag wildcard IAM principals or actions (`*`), overly permissive security
  groups or CIDRs (`0.0.0.0/0`), unencrypted storage, or plain HTTP endpoints
  without clear justification.
- Verify sensitive inputs and outputs declare `sensitive = true` and secrets are
  never hardcoded in `.tf`, `.tfvars`, or `locals`.

## Variables, Validation, and Modules

- Check `variables.tf` for explicit `type` constraints, clear `description`
  fields, safe defaults, and `validation` blocks on constrained inputs.
- Check `outputs.tf` for clear descriptions and matching `sensitive = true`
  flags when referencing sensitive values.
- Verify `try` / `coalesce` / `lookup` expressions do not silently hide
  misconfigured required variables.
- Check `versions.tf` / `terraform.tf` and module blocks for pinned provider
  and module version constraints.
- For Juju Terraform provider resources (`juju_application`,
  `juju_integration`, `juju_offer`, `juju_secret`), verify channel/revision
  pinning, `trust = true` justification, and relation endpoint names.
- Verify `README.md` or `MODULE_SPECS.md` stays synced when `terraform-docs` is
  used in the repository.
