from pathlib import Path
from typing import Any

import mkdocs_gen_files

MASK = """
### {name}

*Type:* `{type}`

*Default:* `{default}`

-----------

"""
DEFAULTS: dict[str, tuple[Any, ...]] = {}
TABLE = []
TABLE.append("# Settings")
TABLE.append("")
TERMS = {}

index = "settings.md"

FILE = Path("src/hope_dashboard/config/__init__.py").absolute()
source = FILE.read_text()
# Execute only the settings declarations. The module tail instantiates SmartEnv and
# loads the Celery app; the relative import in that tail cannot resolve when this
# file is executed standalone during a docs build.
declarations = source.split("\nenv = SmartEnv", 1)[0]
if declarations == source:
    raise RuntimeError(f"Could not find the settings declarations in {FILE}")
exec(compile(declarations, str(FILE), "exec"))  # noqa: S102

for k, v in DEFAULTS.items():
    TERMS[k] = MASK.format(name=k, type=v[0], default=v[1])

TABLE.extend([TERMS[term] for term in sorted(TERMS.keys())])


with mkdocs_gen_files.open(index, "w") as f:
    f.writelines("\n".join(TABLE))
mkdocs_gen_files.set_edit_path(index, "get_settings.py")
