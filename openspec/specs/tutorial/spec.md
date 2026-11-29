# tutorial Specification

## Purpose
Define the structure and required files for the `examples/tutorial` Terraform deployment example.
## Requirements
### Requirement: Tutorial Folder Structure
The repository SHALL contain an `examples/tutorial` folder that demonstrates deployment.

#### Scenario: Verify files exist
- **WHEN** the operator inspects the `examples/tutorial` directory
- **THEN** `main.tf`, `variables.tf`, `providers.tf`, `integrations.tf`, and `README.md` SHALL exist
