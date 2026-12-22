import json,wave,sys,numpy as np
from faster_whisper import WhisperModel
P='MechWarrior 2: 31st Century Combat. BattleTech, Clan Wolf, Clan Jade Falcon, Khan, Inner Sphere, Crusader, Warden, Trial of Refusal, Star Commander, Galaxy Commander, nav point, HPG, DropShip, Keshik, freebirth, surat, quiaff, aff, neg, bondsman, isorla.'
wm=WhisperModel('large-v3',device='cuda',compute_type='float16'); I=json.load(open('work/voice/idx.json')); O={}
for h,m in I.items():
    if m['sec']<.55: continue
    w=wave.open(f'work/voice/wav/{h}.wav'); a=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype('f4')/32768; r=w.getframerate()
    a=np.interp(np.arange(int(len(a)*16000/r))*r/16000,np.arange(len(a)),a).astype('f4'); a=np.concatenate([np.zeros(3200,'f4'),a,np.zeros(4800,'f4')])
    s,_=wm.transcribe(a,language='en',beam_size=5,initial_prompt=P,condition_on_previous_text=False,word_timestamps=True)
    O[h]=[[round(x.start-.2,2),round(x.end-.2,2),x.text.strip(),round(x.no_speech_prob,2),round(x.avg_logprob,2),[[q.word,round(q.start-.2,2),round(q.end-.2,2)] for q in x.words]] for x in s]
json.dump(O,open('work/voice/asr.json','w'),ensure_ascii=False)
for h,s in O.items():
    m=I[h]; print(h,m['use'][0][0],m['use'][0][1],len(m['use']),m['sec'],'|',' // '.join(f'[{x[0]}-{x[1]} ns{x[3]} lp{x[4]}] {x[2]}' for x in s))
