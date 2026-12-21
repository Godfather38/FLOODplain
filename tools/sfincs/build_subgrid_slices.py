"""Run the unmodified parameter script, with the official subgrid builder limited to one slice of its own blocks.

The builder already works block by block and each cell's table depends only on the terrain under it. This
wrapper adds one line after each of the builder's two `ib += 1` block counters: skip the block unless it
belongs to this slice (block number modulo the slice count), and note the time it started. Nothing else in
the builder or the terrain math is touched. `stitch` then combines the slices and checks that no table
entry was written by two slices and none was left unwritten.
"""
import argparse,json,os,sys,time,importlib.util
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
BUILDER=Path('.sfincs-runs/cht-refinement-source/subgrid_quadtree_builder.py')
HOOK='''
import json as _json, os as _os, time as _time
_SLICE=int(_os.environ['SUBGRID_SLICE']); _SLICES=int(_os.environ['SUBGRID_SLICES']); _LOG=_os.environ['SUBGRID_PROGRESS']
def _slice_take(ilev, kind, ib, total):
    if ib % _SLICES != _SLICE: return False
    with open(_LOG,'a') as f: f.write(_json.dumps({'t':_time.time(),'lev':int(ilev),'kind':kind,'ib':int(ib),'blocks':int(total)})+'\\n')
    return True
'''
TABLES=['z_zmin','z_zmax','z_volmax','z_level','uv_zmin','uv_zmax','uv_havg','uv_nrep','uv_pwet','uv_ffit','uv_navg']

def patched_builder(folder):
    lines=BUILDER.read_text(encoding='utf-8').split('\n');out=[];sites=0
    for line in lines:
        out.append(line)
        if line.strip()=='ib += 1':
            kind=['z','uv'][sites];sites+=1;pad=line[:len(line)-len(line.lstrip())]
            out.append(f"{pad}if not _slice_take(ilev, '{kind}', ib, nrbn * nrbm): continue")
    if sites!=2:raise ValueError('Builder block loops changed')
    target=folder/'subgrid_quadtree_builder_sliced.py';target.write_text(HOOK+'\n'.join(out),encoding='utf-8');return target

def run_slice(a):
    out=a.output/f'slice-{a.slice}';out.mkdir(parents=True,exist_ok=True)
    os.environ.update(SUBGRID_SLICE=str(a.slice),SUBGRID_SLICES=str(a.slices),SUBGRID_PROGRESS=str(out/'progress.jsonl'))
    builder=patched_builder(out)
    source=(HERE/'prepare_route_case_parameters.py').read_text(encoding='utf-8')
    old="'.sfincs-runs/cht-refinement-source/subgrid_quadtree_builder.py'";check="raise ValueError('Uncovered local terrain reached native subgrid tables')"
    stop="cn_raster=rioxarray.open_rasterio"
    if source.count(old)!=1 or source.count(check)!=1 or source.count(stop)!=1:raise ValueError('Parameter script changed')
    # A slice leaves other slices' entries at zero, so the zero-terrain check moves to stitch; a slice stops after its table.
    source=source.replace(old,repr(str(builder))).replace(check,'pass').replace(stop,"return\n cn_raster=rioxarray.open_rasterio")
    sys.argv=['prepare_route_case_parameters.py','--output',str(out),'--mesh',str(a.mesh),'--context',str(a.context)]+sum((['--extra-fine',str(e)] for e in a.extra_fine),[])
    scope={'__name__':'sliced_parameters','__file__':str(HERE/'prepare_route_case_parameters.py')};exec(compile(source,'prepare_route_case_parameters.py','exec'),scope);scope['main']()
    with open(out/'progress.jsonl','a') as f:f.write(json.dumps({'t':time.time(),'done':True})+'\n')

def stitch(a):
    import xarray as xr
    parts=[xr.open_dataset(a.output/f'slice-{i}'/'sfincs_subgrid.nc').load() for i in range(a.slices)];result=parts[0].copy(deep=True);report={}
    for name in TABLES:
        stack=np.stack([p[name].values for p in parts]);written=(stack!=0)
        if name in ('z_zmin','uv_zmin'):
            count=written.sum(0)
            if (count>1).any():raise ValueError(f'{name}: {int((count>1).sum())} entries written by more than one slice')
            if (count==0).any():raise ValueError(f'{name}: {int((count==0).sum())} entries not written (uncovered terrain or a missing block)')
        if (written.sum(0)>1).any():raise ValueError(f'{name}: overlapping slices')
        result[name].values[:]=stack.sum(0);report[name]={'entries':int(result[name].size),'finite':bool(np.isfinite(result[name].values).all())}
    for name in ['z_zmin','uv_zmin']:
        if not np.isfinite(result[name]).all() or float(result[name].min())<=0:raise ValueError('Uncovered local terrain reached native subgrid tables')
    a.final.mkdir(parents=True,exist_ok=True);result.to_netcdf(a.final/'sfincs_subgrid.nc');print(json.dumps(report))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=['slice','stitch']);p.add_argument('--output',type=Path,required=True);p.add_argument('--slices',type=int,required=True);p.add_argument('--slice',type=int);p.add_argument('--mesh',type=Path);p.add_argument('--context',type=Path);p.add_argument('--extra-fine',type=Path,action='append',default=[]);p.add_argument('--final',type=Path);a=p.parse_args()
    run_slice(a) if a.mode=='slice' else stitch(a)
