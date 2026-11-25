"""Replay a captured experiment without opening a window."""
from pathlib import Path
import argparse, json, math, subprocess
ROOT = Path(__file__).resolve().parent

def replay(config_path, output):
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    if config.get("schema_version") != 1 or config.get("scene") != 3:
        raise ValueError("Unsupported experiment configuration")
    for key in ("force", "dt", "friction"):
        if not isinstance(config[key], (int, float)) or not math.isfinite(config[key]):
            raise ValueError(f"Invalid {key}")
    if config["dt"] <= 0 or config["friction"] < 0:
        raise ValueError("dt must be positive and friction nonnegative")
    for key in ("iterations", "frames", "save_every"):
        if type(config[key]) is not int or config[key] < 1:
            raise ValueError(f"Invalid {key}")
    frames=config.get("capture_frames", [])
    if any(type(x) is not int or x < 0 for x in frames):
        raise ValueError("Invalid capture_frames")
    output_path=Path(output)
    if not output_path.is_absolute(): output_path=ROOT/output_path
    if output_path.exists(): raise FileExistsError("Use a new output directory")
    args=[str(ROOT/"bin/mesh2yarns_debug.exe"), "--debug", "--hidden", "--scene=3",
          f"--force={config['force']}", f"--dt={config['dt']}",
          f"--friction={config['friction']}", f"--iterations={config['iterations']}",
          f"--frames={config['frames']}", f"--save-every={config['save_every']}",
          f"--outputdir={output}"]
    args.append(f"--physics-sequence={config.get('physics_sequence', 0)}")
    args.append(f"--sequence-start={config.get('sequence_start', 1)}")
    if frames: args.append("--capture-frames="+",".join(map(str,frames)))
    subprocess.run(args,cwd=ROOT,check=True)

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config",type=Path)
    parser.add_argument("output",help="New output folder, relative to this program or absolute")
    args=parser.parse_args()
    replay(args.config.resolve(),args.output)
