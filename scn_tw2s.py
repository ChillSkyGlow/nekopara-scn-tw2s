import json
import shutil
import subprocess
from pathlib import Path

from opencc import OpenCC

# ================= 路径配置 =================
BASE_DIR = Path(__file__).resolve().parent
FREEMOTE_DIR = BASE_DIR / "freemote"  # 若工具在其他位置，可改为绝对路径
IN_DIR = BASE_DIR / "in"
OUT_BASE = BASE_DIR / "out"

DIR_DECOMPILED = OUT_BASE / "1_decompiled"
DIR_TXT_TW = OUT_BASE / "2_txt_twcn"
DIR_TXT_ZH = OUT_BASE / "3_txt_zhcn"
DIR_JSON_ZH = OUT_BASE / "4_json_zhcn"
DIR_SCN_ZH = OUT_BASE / "5_scn_zhcn"

cc = OpenCC("tw2s")


def resolve_tool(exe_name: str) -> Path:
    """定位 FreeMote 可执行文件（优先查找 FREEMOTE_DIR，其次查找系统 PATH）"""
    local_exe = FREEMOTE_DIR / exe_name
    if local_exe.exists():
        return local_exe.resolve()
    in_path = shutil.which(exe_name)
    if in_path:
        return Path(in_path).resolve()
    raise FileNotFoundError(f"未找到 {exe_name}，请将其放入 {FREEMOTE_DIR} 或修改脚本中的 FREEMOTE_DIR")


def run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    """在指定工作目录下执行外部命令行工具"""
    res = subprocess.run(
        cmd,
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
        raise RuntimeError(f"命令执行失败 (exit={res.returncode}): {' '.join(cmd)}\nSTDOUT: {res.stdout}\nSTDERR: {res.stderr}")
    return res


def convert_tc_node(node, tw_lines: list[str], zh_lines: list[str]):
    """递归转换繁中块内的字符串，并记录到对照列表"""
    if isinstance(node, str):
        zh_str = cc.convert(node)
        if node.strip():
            tw_lines.append(node.strip())
            zh_lines.append(zh_str.strip())
        return zh_str
    if isinstance(node, list):
        return [convert_tc_node(item, tw_lines, zh_lines) for item in node]
    return node


def process_single_scn(scn_path: Path, decompile_exe: Path, build_exe: Path) -> None:
    orig_name = scn_path.name  # 例如 00_01.ks.scn
    base_stem = orig_name.removesuffix(".scn")  # 例如 00_01.ks
    txt_stem = base_stem.removesuffix(".ks")  # 例如 00_01

    # --- 步骤 1：复制至工作区并用 PsbDecompile 反编译为 JSON ---
    work_scn = DIR_DECOMPILED / orig_name
    shutil.copy2(scn_path, work_scn)
    dec_res = run_cmd([str(decompile_exe), work_scn.name], cwd=DIR_DECOMPILED)
    work_scn.unlink(missing_ok=True)

    decompiled_json = DIR_DECOMPILED / f"{base_stem}.json"
    decompiled_resx = DIR_DECOMPILED / f"{base_stem}.resx.json"
    if not decompiled_json.exists():
        raise FileNotFoundError(f"反编译失败，未生成 {decompiled_json}\nSTDOUT: {dec_res.stdout}\nSTDERR: {dec_res.stderr}")

    # --- 步骤 2：解析 JSON，提取 twcn/zhcn 文本并原地替换繁中槽位 ---
    data = json.loads(decompiled_json.read_text(encoding="utf-8"))
    scenes = data.get("scenes")

    tw_results: list[str] = []
    zh_results: list[str] = []

    if isinstance(scenes, list):
        for scene in scenes:
            if not isinstance(scene, dict):
                continue
            texts = scene.get("texts")
            if not isinstance(texts, list):
                continue

            for entry in texts:
                if not isinstance(entry, list) or len(entry) <= 2:
                    continue
                lang_blocks = entry[2]
                if not isinstance(lang_blocks, list) or len(lang_blocks) < 3:
                    continue

                lang_blocks[2] = convert_tc_node(lang_blocks[2], tw_results, zh_results)

    # 输出繁简对照 txt
    (DIR_TXT_TW / f"{txt_stem}.txt").write_text("\n".join(tw_results), encoding="utf-8")
    (DIR_TXT_ZH / f"{txt_stem}.txt").write_text("\n".join(zh_results), encoding="utf-8")

    # 输出翻译后的 .ks.json，并复制配套 .resx.json 供 PsBuild 使用
    zh_json_path = DIR_JSON_ZH / f"{base_stem}.json"
    zh_json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    if decompiled_resx.exists():
        shutil.copy2(decompiled_resx, DIR_JSON_ZH / f"{base_stem}.resx.json")

    # --- 步骤 3：通过目录快照捕获 PsBuild 生成的新文件并重命名还原 ---
    before_json_dir = {p.resolve() for p in DIR_JSON_ZH.iterdir()}
    before_tool_dir = {p.resolve() for p in build_exe.parent.iterdir()}

    build_res = run_cmd([str(build_exe), zh_json_path.name], cwd=DIR_JSON_ZH)

    new_files = [p for p in DIR_JSON_ZH.iterdir() if p.is_file() and p.resolve() not in before_json_dir]
    if not new_files:
        new_files = [p for p in build_exe.parent.iterdir() if p.is_file() and p.resolve() not in before_tool_dir]

    if not new_files:
        existing = [p.name for p in DIR_JSON_ZH.iterdir()]
        raise FileNotFoundError(f"编译后未检测到新生成的文件。\n当前 {DIR_JSON_ZH} 内文件: {existing}\nPsBuild STDOUT: {build_res.stdout.strip()}")

    built_psb = new_files[0]
    final_scn = DIR_SCN_ZH / orig_name
    shutil.move(str(built_psb), str(final_scn))

    # 校验文件头是否为标准 PSB\0 (50 53 42 00) 或 mdf\0 (6D 64 66 00)
    magic = final_scn.read_bytes()[:4]
    if magic not in (b"PSB\x00", b"mdf\x00"):
        raise ValueError(f"文件头校验异常 ({magic.hex()}): {final_scn}")

    print(f"[完成] {orig_name} -> 提取 {len(tw_results)} 条文本 -> 产物 {built_psb.name} 已重命名为 {final_scn.name}")


def main() -> None:
    if not IN_DIR.exists():
        print(f"未找到输入目录: {IN_DIR}")
        return

    decompile_exe = resolve_tool("PsbDecompile.exe")
    build_exe = resolve_tool("PsBuild.exe")

    for d in (DIR_DECOMPILED, DIR_TXT_TW, DIR_TXT_ZH, DIR_JSON_ZH, DIR_SCN_ZH):
        d.mkdir(parents=True, exist_ok=True)

    scn_files = sorted(IN_DIR.glob("*.scn"))
    if not scn_files:
        print(f"未在 {IN_DIR} 中找到 .scn 文件")
        return

    for scn in scn_files:
        process_single_scn(scn, decompile_exe, build_exe)

    print(f"\n全部处理完成！可直接封包的 .scn 文件位于: {DIR_SCN_ZH}")


if __name__ == "__main__":
    main()
