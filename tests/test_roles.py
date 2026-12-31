"""Role characters: the studio draws them (studio/src/scenes/Roles.tsx) and spec_guide must name every one."""
import os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def _roles():
    src = open(os.path.join(ROOT, "studio", "src", "scenes", "Roles.tsx"), encoding="utf-8").read()
    block = src[src.index("export const ROLES"):src.index("export const ROLE_NAMES")]
    return set(re.findall(r"^  (\w+): \{ skin", block, re.M))

def test_roles_documented():
    guide = open(os.path.join(ROOT, "pipeline", "spec_guide.md"), encoding="utf-8").read()
    roles = _roles()
    assert {"mughal", "british_king", "farmer", "doctor"} <= roles
    for r in roles:
        assert f"`{r}`" in guide, f"role {r} is drawn but not documented in spec_guide.md"
