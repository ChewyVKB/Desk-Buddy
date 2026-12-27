"""Copies the robot's own screen, and the pictures of its body, into this folder, so what you see here is what the robot shows. Run after changing it:
python tools/from_robot.py

The robot loads its files as modules; this page also has to open straight from a folder, where browsers refuse modules."""
import pathlib
import re
import shutil

here = pathlib.Path(__file__).resolve().parent.parent
robot = here.parent / "software" / "deskbuddy" / "edge" / "ui"
out = here / "screen"
out.mkdir(exist_ok=True)
for name in ("text", "face", "cards", "glass", "where", "shape", "body", "people"):
    code = (robot / f"{name}.js").read_text("utf-8").replace("\r\n", "\n")
    needs = re.findall(r"^import \{ ([^}]+) \} from '[^']+';\n", code, re.M)
    gives = re.findall(r"^export (?:async )?(?:function|class|const) (\w+)", code, re.M)
    code = re.sub(r"^import .*;\n", "", code, flags=re.M)
    code = re.sub(r"^export ", "", code, flags=re.M)
    lines = ["'use strict';", "// Made by tools/from_robot.py from the robot's own file. Change that one.", "{"]
    if needs:
        lines.append(f"const {{ {', '.join(needs)} }} = window.Buddy;")
    lines += [code.strip(), f"window.Buddy = Object.assign(window.Buddy ?? {{}}, {{ {', '.join(gives)} }});", "}"]
    (out / f"{name}.js").write_text("\n".join(lines) + "\n", "utf-8", newline="\n")
    print(name, "gives", ", ".join(gives))
for name in ("style.css", "body.css"):
    shutil.copy(robot / name, out / name)
shutil.copytree(robot / "body", here / "robot", dirs_exist_ok=True)
