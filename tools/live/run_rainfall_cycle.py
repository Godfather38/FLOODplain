"""One experimental end-to-end run using existing preparation and export runners."""
import argparse,json,os,subprocess,time
from pathlib import Path
from run_live_sfincs import prepare as prepare_coarse,export as export_coarse,newest_cycle,ISO
from run_live_all_route import prepare as prepare_native,export as export_native
from collect_rainfall import build
from experimental_case import apply_case

def run(args):
    root=Path(args.work).resolve()
    engine=Path(args.engine).resolve()
    if root.exists():raise FileExistsError("Use a new isolated run directory")
    root.mkdir(parents=True)
    began=time.perf_counter()
    prepared=root/"hrrr";candidate=root/"fused";output=root/"output"
    if args.case:
        from datetime import datetime,timezone
        cycle=newest_cycle(datetime.now(timezone.utc).replace(tzinfo=None))
        os.chdir(Path(args.data_root).resolve())
        prepare_native(args.case,prepared,ISO(cycle))
    else:prepare_coarse(Path(args.case_archive).resolve(),prepared)
    bundle=build(prepared,root/"rainfall",root/"cache")
    forcing=apply_case(prepared,candidate,bundle,"C")
    preparation_seconds=time.perf_counter()-began
    name="floodplain-fusion-"+str(os.getpid())
    command=["docker","run","--rm","--name",name,"--network","none","--cpus","2",
        "--mount",f"type=bind,source={root},target=/work",
        "--mount",f"type=bind,source={engine},target=/engine,readonly",
        "--workdir","/work/fused","--env","OMP_NUM_THREADS=2",
        args.image,"/engine/sfincs"]
    try:
        result=subprocess.run(command,capture_output=True,text=True,timeout=3600)
    except subprocess.TimeoutExpired:
        subprocess.run(["docker","stop",name],check=False,capture_output=True)
        raise
    (candidate/"solver.log").write_text(result.stdout+result.stderr)
    if result.returncode or "Simulation finished" not in result.stdout:
        raise RuntimeError("Solver did not complete; no experimental output published")
    if args.case:export_native(args.case,candidate,output)
    else:export_coarse(candidate,output)
    report={"preparation_seconds":preparation_seconds,"end_to_end_seconds":time.perf_counter()-began,
            "rainfall":forcing,"production_published":False}
    (root/"run-result.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument("--case-archive");group.add_argument("--case",choices=["northern","picture-rocks","gates"])
    p.add_argument("--data-root",default=".");p.add_argument("--work",required=True);p.add_argument("--engine",required=True)
    p.add_argument("--image",default="floodplain-local-sfincs-20261206")
    run(p.parse_args())
