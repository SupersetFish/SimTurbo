"""Regenerate only after reviewing a game patch and passing the contract tests.
Run on the matching Sims 4 CPython 3.7 x64 runtime with the two original game archives.
"""
import ast
import hashlib
import marshal
import os
import runpy
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "src", "simturbo_l1")


def dependencies(member, path):
    if member == "zone.pyc":
        return "ALL"
    if member in ("time_service.pyc", "scheduling.pyc", "elements.pyc") or path == "Sim.push_super_affordance":
        return "timeline_guard pacing_controller"
    if member.startswith("reservation/") or path == "GameObject.may_reserve":
        return "reservation_accel autonomy_pruner"
    if member.startswith("broadcasters/"):
        return "env_score_accel" if "environment_score" in member else "broadcaster_accel"
    if member == "postures/posture_graph.pyc" or member == "algos.pyc":
        return "posture_graph_accel"
    if member == "postures/posture_scoring.pyc":
        return "posture_cache"
    if member.startswith("filters/"):
        return "sim_filter_accel npc_lod"
    if member.startswith("situations/") or "spawner" in member:
        return "npc_lod"
    if member.startswith("autonomy/"):
        return "autonomy_pruner frame_governor hotpath_accel npc_lod"
    if member == "caches.pyc":
        return "cache_accel hotpath_accel posture_cache"
    if member.startswith("event_testing/"):
        return "cache_accel hotpath_accel"
    if member.startswith(("objects/", "crafting/", "sims/", "households/")):
        return "autonomy_pruner hotpath_accel"
    return "hotpath_accel"


def generate(directory, version):
    if sys.version_info[:2] != (3, 7) or not all(x.isdigit() for x in version.split(".")):
        raise ValueError("Use CPython 3.7 and the reviewed game build number")
    fingerprint = runpy.run_path(os.path.join(SOURCE, "compat.py"))["fingerprint"]
    with open(os.path.join(ROOT, "tests", "test_simturbo_all.py"), encoding="utf8") as f:
        tree = ast.parse(f.read())
    contract_list = next(a.value for a in ast.walk(tree) if isinstance(a, ast.Assign)
                         and getattr(a.targets[0], "id", "") == "contracts")
    count = 0
    lines = ["# Reviewed game script fingerprints. Regenerate with tools/refresh_compat.py.",
             "REFERENCE = " + repr(version), "CHECKS = {"]
    for code, archive in (("SIM_ZIP", "simulation.zip"), ("CORE_ZIP", "core.zip")):
        members = {}
        for item in contract_list.elts:
            if item.elts[0].id == code:
                member = ast.literal_eval(item.elts[1])
                members.setdefault(member, []).append(".".join(ast.literal_eval(item.elts[2])))
        lines.append("    %r: {" % archive)
        with zipfile.ZipFile(os.path.join(directory, archive)) as zf:
            for member in sorted(members):
                raw = zf.read(member)[16:]
                module = marshal.loads(raw)
                lines.append("        %r: (%r, (" % (member, hashlib.sha256(raw).hexdigest()))
                for path in members[member]:
                    signature = fingerprint(module, path)
                    if not signature:
                        raise ValueError(member + ":" + path)
                    count += 1
                    lines.append("            %r," % ((path, signature, dependencies(member, path)),))
                lines.append("        )),")
        lines.append("    },")
    lines.append("}")
    if count != 94:
        raise ValueError("Review contract count before updating")
    with open(os.path.join(SOURCE, "compat_data.py"), "w", encoding="utf8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("Generated", count, "game checks for", version)


if __name__ == "__main__":
    generate(os.environ["SIMTURBO_GAMEPLAY"], os.environ["SIMTURBO_GAME_BUILD"])
