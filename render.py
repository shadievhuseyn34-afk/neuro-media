"""NEURO MEDIA: render an approved public test script to vertical MP4."""
import json, math, os, re, subprocess, wave, array, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
try:
    from piper_tts import PiperVoice, SynthesisConfig
except ImportError:
    from piper import PiperVoice, SynthesisConfig

ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
OUT=ROOT/"output"
OUT.mkdir(exist_ok=True)
story=json.loads((ROOT/"story.json").read_text(encoding="utf-8"))
assert re.fullmatch(r"[A-Za-z0-9_-]+", story["id"])
assert 1<=len(story["scenes"])<=8
voice=PiperVoice.load(str(ROOT/"ru_RU-dmitri-medium.onnx"))
FPS=30
W,H=540,960
fontpath="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
boldpath="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def font(size,bold=False): return ImageFont.truetype(boldpath if bold else fontpath,size)
def center(draw,xy,s,f,fill): draw.text(xy,s,font=f,fill=fill,anchor="mm")
def wrap(draw,text,f,width):
    lines=[]; line=""
    for word in text.split():
        trial=(line+" "+word).strip()
        if line and draw.textlength(trial,font=f)>width:
            lines.append(line); line=word
        else: line=trial
    if line: lines.append(line)
    return lines
def roundrect(d,rect,r,fill,outline=None,width=1): d.rounded_rectangle(rect,r,fill=fill,outline=outline,width=width)
def human(d,x,y,active,t):
    y+=int(math.sin(t*4)*4)
    d.ellipse((x-77,y+117,x+77,y+275),fill="#17223C")
    roundrect(d,(x-82,y+85,x+82,y+220),36,"#597BFF")
    d.ellipse((x-70,y-70,x+70,y+80),fill="#F4B990")
    d.pieslice((x-74,y-86,x+74,y+35),180,360,fill="#28334B")
    for dx in (-24,24):
        d.ellipse((x+dx-5,y-7,x+dx+5,y+5),fill="#17223C")
    mouth=4+int((math.sin(t*22)+1)*7) if active else 3
    d.ellipse((x-13,y+32-mouth,x+13,y+32+mouth),fill="#803F42")
def robot(d,x,y,active,t):
    y+=int(math.sin(t*5+1)*5)
    roundrect(d,(x-83,y+75,x+83,y+220),38,"#134F55")
    roundrect(d,(x-82,y-66,x+82,y+87),34,"#50E4C0")
    roundrect(d,(x-63,y-42,x+63,y+63),24,"#152A39")
    for dx in (-25,25): d.ellipse((x+dx-8,y-10,x+dx+8,y+6),fill="#75F8DA")
    mouth=3+int((math.sin(t*20)+1)*6) if active else 2
    roundrect(d,(x-18,y+28-mouth,x+18,y+28+mouth),3,"#75F8DA")
    d.line((x,y-66,x,y-94),fill="#50E4C0",width=5)
    d.ellipse((x-8,y-105,x+8,y-89),fill="#F7D97D")
clips=[]
for i,s in enumerate(story["scenes"]):
    speech=s.get("speech",s["text"])
    assert 0<len(speech)<=250
    p=OUT/f"line-{i}.wav"
    with wave.open(str(p),"wb") as w:
        voice.synthesize_wav(speech,w,syn_config=SynthesisConfig(length_scale=1.04,volume=0.82))
    with wave.open(str(p),"rb") as w:
        rate=w.getframerate()
        assert w.getnchannels()==1 and w.getsampwidth()==2
        samples=w.readframes(w.getnframes())
        dur=len(samples)/2/rate
    peak=max(abs(v) for v in array.array("h",samples))
    assert dur>0.5 and peak>200, "Missing speech"
    frames=math.ceil(max(5,dur+0.9)*FPS)
    clips.append((s,samples,rate,dur,frames))
assert len(set(c[2] for c in clips))==1
rate=clips[0][2]
total=sum(c[4] for c in clips)/FPS
assert 15<=total<=40, f"Duration {total} outside range"
audio=OUT/"speech.wav"
with wave.open(str(audio),"wb") as w:
    w.setparams((1,2,rate,0,"NONE","not compressed"))
    prev=0
    for s,samples,rate,dur,frames in clips:
        n=round((prev+frames)*rate/FPS)-round(prev*rate/FPS)
        lead=round(.3*rate)
        assert n>=lead+len(samples)//2
        w.writeframes(b"\0\0"*lead+samples+b"\0\0"*(n-lead-len(samples)//2))
        prev+=frames
target=OUT/(story["id"]+".mp4")
cmd=["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","pipe:0","-i",str(audio),"-vf","scale=1080:1920:flags=lanczos","-c:v","libx264","-preset","fast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-af","highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=7","-movflags","+faststart",str(target)]
proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
try:
    elapsed=0
    for i,(s,samples,rate,dur,frames) in enumerate(clips):
        is_ai=s["speaker"]=="ИИ"
        for j in range(frames):
            t=j/FPS
            dtime=elapsed+t
            im=Image.new("RGB",(W,H),"#101A2B"); d=ImageDraw.Draw(im)
            for k in range(18):
                x=(k*127+int(dtime*12))%W
                y=(k*93+int(dtime*7))%H
                d.ellipse((x,y,x+3,y+3),fill="#30435B")
            center(d,(W//2,60),"NEURO MEDIA",font(24,True),"#64E7C8")
            for n,line in enumerate(wrap(d,story["title"],font(34,True),480)):
                center(d,(W//2,125+n*43),line,font(34,True),"#FFFFFF")
            roundrect(d,(22,225,518,625),32,"#21324A")
            human(d,144,377,not is_ai and .3<=t<=dur+.3,t)
            robot(d,395,377,is_ai and .3<=t<=dur+.3,t)
            center(d,(144,590),"ПАРЕНЬ",font(20,True),"#D5DFF6")
            center(d,(395,590),"ИИ",font(20,True),"#75F8DA")
            x=395 if is_ai else 144
            d.ellipse((x-7,243,x+7,257),fill="#75F8DA")
            roundrect(d,(28,653,512,853),25,"#F3F6FB")
            f=font(33,True)
            lines=wrap(d,s["text"],f,438)
            if len(lines)>4: f=font(26,True); lines=wrap(d,s["text"],f,438)
            for n,line in enumerate(lines):
                center(d,(270,753+(n-(len(lines)-1)/2)*39),line,f,"#17223C")
            center(d,(270,885),"AI-анимация • Юмор",font(18),"#B7C7DA")
            roundrect(d,(38,918,502,928),5,"#293C54")
            progress=38+int(464*(dtime/total))
            if progress>38: roundrect(d,(38,918,progress,928),5,"#64E7C8")
            proc.stdin.write(im.tobytes())
        elapsed+=frames/FPS
finally:
    proc.stdin.close()
if proc.wait()!=0: raise RuntimeError("FFmpeg failed")
meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(target)]))
v=next(s for s in meta["streams"] if s["codec_type"]=="video")
a=next(s for s in meta["streams"] if s["codec_type"]=="audio")
assert (v["width"],v["height"],v["codec_name"],v["r_frame_rate"])==(1080,1920,"h264","30/1")
assert a["codec_name"]=="aac" and 15<=float(meta["format"]["duration"])<=40.1
subprocess.run(["ffmpeg","-v","error","-i",str(target),"-f","null","-"],check=True)
report={"id":story["id"],"filename":target.name,"duration":float(meta["format"]["duration"]),"bytes":target.stat().st_size,"video":"H.264 1080x1920 30 fps","audio":"AAC; Piper Dmitri; speech waveform nonzero","speech_verified_by_human":False,"status":"rendered_not_approved"}
(OUT/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False))
