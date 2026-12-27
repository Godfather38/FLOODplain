"""Reconstruct private inputs from pinned public archives or the original offline package."""
import argparse
import base64
import concurrent.futures
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.request import urlopen
import zipfile

import prepare
from prepare import INPUT, digest
from verify import verified

REPO='Godfather38/FLOODplain'
DATA='091b0c31aa62624c02bcf748858d8e1b118d3b2c'
BASE='5f394c6189602f7b4eb18eec6b5326888c279574'
MANIFEST='c0f8b790d8c5fcf38f81de2479fb7502e4639446da53db2a5fa6db787d6f833d'
PACKAGE='267b93094ffb92b245145dc9a4b8f51496221ded9945aa68ea09af06e8dcf832'


def fetch(path,expected):
    if path.is_file() and digest(path)==expected:
        return
    ref,key=(DATA,path.name) if path.suffix=='.npz' else (BASE,'tools/closure/data/'+path.name)
    urls=[f'https://raw.githubusercontent.com/{REPO}/{ref}/{key}',
          f'https://api.github.com/repos/{REPO}/contents/{key}?ref={ref}']
    for i,url in enumerate(urls):
        try:
            with urlopen(url,timeout=40) as r:
                blob=r.read(4*1024**2)
            if i:
                blob=base64.b64decode(json.loads(blob)['content'])
            partial=path.with_suffix(path.suffix+'.part')
            partial.write_bytes(blob)
            if digest(partial)!=expected:
                raise ValueError('Wrong download hash')
            partial.replace(path)
            return
        except (OSError,ValueError,KeyError) as exc:
            if i:raise RuntimeError('Could not verify '+path.name) from exc


def local_references(bundle,manifest):
    """Load the prior baseline and public pin profiles only on the experiment host."""
    names=('frozen.json','points.json')
    if all((INPUT/n).is_file() and digest(INPUT/n)==manifest['sha256'][n] for n in names):
        return
    if any((INPUT/n).exists() for n in names):
        raise ValueError('Reference mismatch. Use a fresh experiment directory.')
    if bundle:
        if digest(bundle)!=PACKAGE:raise ValueError('Package hash mismatch')
        with zipfile.ZipFile(bundle) as z:
            blobs={n:z.read('MetroNow/inputs/'+n) for n in names}
    else:
        js="""import {points} from './public/metro-model.js';
import {model,profiles} from './public/metro-heights.js';
console.log(JSON.stringify(model));
console.log(JSON.stringify(points.map(p=>({...p,profile:profiles[p.id]}))));"""
        lines=subprocess.check_output(['node','--input-type=module','-e',js],cwd=INPUT.parents[3]).splitlines()
        if len(lines)!=2:raise ValueError('Unexpected local reference export')
        blobs={n:line+b'\n' for n,line in zip(names,lines)}
    import hashlib
    if any(hashlib.sha256(blobs[n]).hexdigest()!=manifest['sha256'][n] for n in names):
        raise ValueError('Wrong local reference version')
    for name in names:
        (INPUT/name).write_bytes(blobs[name])


def stage(bundle=None):
    os.umask(0o077)
    if not __debug__:raise RuntimeError('Run without -O so split checks are active')
    if digest(INPUT/'manifest.json')!=MANIFEST:raise ValueError('Manifest mismatch')
    manifest=json.loads((INPUT/'manifest.json').read_text())
    local_references(bundle,manifest)
    for name in ['points.json','frozen.json']:
        if digest(INPUT/name)!=manifest['sha256'][name]:raise ValueError(name)
    files={key+'.npz':row['sha256'] for key,row in manifest['splits'].items()}
    if all((INPUT/k).is_file() and verified(INPUT/k,v) for k,v in files.items()):
        print('Verified existing inputs')
        return
    if any((INPUT/k).exists() for k in files):
        raise ValueError('Partial or changed inputs. Use a fresh private working directory.')
    with tempfile.TemporaryDirectory(dir=INPUT) as folder:
        out=Path(folder)
        if bundle:
            if digest(bundle)!=PACKAGE:raise ValueError('Package hash mismatch')
            with zipfile.ZipFile(bundle) as z:
                for key in files:
                    (out/key).write_bytes(z.read('MetroNow/inputs/'+key))
        else:
            raw=out/'raw'
            raw.mkdir()
            todo=[(raw/k,v) for k,v in manifest['sha256'].items() if k not in ('points.json','frozen.json')]
            with concurrent.futures.ThreadPoolExecutor(4) as pool:
                futures=[pool.submit(fetch,*pair) for pair in todo]
                for future in futures:future.result()
            for name in ['points.json','frozen.json']:
                shutil.copyfile(INPUT/name,out/name)
            prepare.INPUT=out
            try:prepare.prepare(raw)
            finally:prepare.INPUT=INPUT
        for name,expected in files.items():
            if not verified(out/name,expected):raise ValueError('Partition mismatch '+name)
        for name in files:
            (out/name).replace(INPUT/name)
        if not bundle:
            from audit_labels import audit
            print(json.dumps(audit(raw),indent=2))
    print('All three partitions verified')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--bundle',type=Path)
    stage(parser.parse_args().bundle)
