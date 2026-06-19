import yaml
import sys

try:
    with open("Infrastructure/helm/prod-values-akskoreneet.yaml", "r") as f:
        yaml.safe_load(f)
    print("YAML syntax is valid")
except yaml.YAMLError as e:
    print(f"YAML syntax error: {e}")
    if hasattr(e, "problem_mark") and e.problem_mark:
        print(
            f"Error at line {e.problem_mark.line + 1}, column {e.problem_mark.column + 1}"
        )
    sys.exit(1)
