"""Create a frame-addressed editing pack from the clean final master. Requires ffmpeg and ffprobe."""
import hashlib, json, csv, subprocess as sp, sys
from pathlib import Path
def run(*args):
 sp.run(['ffmpeg','-loglevel','error','-nostdin','-y',*map(str,args)],check=True)
def probe(p):
 return json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=r_frame_rate,nb_frames,width,height','-of','json',str(p)]))['streams'][0]
def hashes(p):
 r=sp.check_output(['ffmpeg','-v','error','-i',str(p),'-map','0:v:0','-an','-f','framemd5','-']).decode()
 return [l.split(',')[-1].strip() for l in r.splitlines() if l and not l.startswith('#')]
def split(master,script,out):
 out=Path(out)
 out.mkdir(exist_ok=True)
 ep=json.loads(Path(script).read_text('utf-8-sig'))
 shots=ep['shots'];info=probe(master)
 assert info['r_frame_rate']=='24/1'
 n=int(info['nb_frames'])
 starts=[round(24*s['start']) for s in shots]
 assert starts[0]==0 and all(i<j for i,j in zip(starts,starts[1:])) and starts[-1]<n-1
 keys=','.join(str(f/24) for f in starts)
 src=out/'continuous.mp4'
 run('-i',master,'-an','-c:v','libx264','-preset','veryfast','-crf',14,'-bf',0,'-force_key_frames',keys,'-x264-params','open-gop=0:scenecut=0','-pix_fmt','yuv420p','-movflags','+faststart',src)
 h=hashes(src)
 assert len(h)==n,(len(h),n)
 cmds=['ffmpeg','-y','-loglevel','error']
 for i in starts:cmds.extend(['-ss',str(i/24),'-i',str(src)])
 files=[]
 for j,(a,b) in enumerate(zip(starts,starts[1:]+[n-1])):
  p=out/f'{j+1:02}.mp4';files.append(p)
  cmds.extend(['-map',str(j)+':v:0','-c:v','copy','-frames:v',str(b-a+1),str(p)])
 sp.run(cmds,check=True)
 records=[]
 for j,(a,b,p) in enumerate(zip(starts,starts[1:]+[n-1],files)):
  ch=hashes(p)
  assert h[a:b+1]==ch,(j,a,b,len(ch),ch[0],h[a])
  if j:assert ch[0]==records[-1][-1]
  records.append([p.name,shots[j]['name'],a,b,len(ch),ch[0],ch[-1]])
 with (out/'frames.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['Clip','Subject','First (inclusive)','Last (inclusive)','Frames','First MD5','Last MD5']);w.writerows(records)
 (out/'README.txt').write_text(f'{len(shots)} silent 24 fps clips. Each clip ends on the next clip’s first frame. Drop the first frame of clips 02 onward when assembling. continuous.mp4 already does this. Frame indices in frames.csv are zero-based and inclusive. Hashes are MD5 of decoded YUV frames.\n',encoding='utf8')
 print(n,'frames verified;',len(records)-1,'identical boundaries')
if __name__=='__main__':split(*sys.argv[1:])
