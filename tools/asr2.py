import wave,numpy as np,glob,os
from faster_whisper import WhisperModel
wm=WhisperModel('large-v3',device='cuda',compute_type='float16')
def ld(p):
    w=wave.open(p); a=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype('f4').reshape(-1,w.getnchannels()).mean(1)/32768; r=w.getframerate()
    return np.interp(np.arange(int(len(a)*16000/r))*r/16000,np.arange(len(a)),a).astype('f4')
P={'IN':'BattleMech pilots over radio. HQ, Alpha Assault, Bravo Cadet, Summoner, bandits, visual, lock on.','FI':'Clan Jade Falcon. Turkina, Kerensky, Terra, Eden, Crusaders.','WI':'Clan Wolf. Kerensky, Remembrance, Exodus, Arcadia, Bloodnames, Terra, Wardens.','FW':'Clan Jade Falcon. Warden Wolf, Terra.','WW':'Clan Wolf. Warden Way, Terra, Kerensky, Eden.'}
for n in P:
    for src in(f'work/voice/dm/htdemucs/{n}/vocals.wav',f'work/voice/mv/{n}.wav'):
        a=ld(src)
        for pr in(None,P[n]):
            s,_=wm.transcribe(a,language='en',beam_size=8,initial_prompt=pr,condition_on_previous_text=False,vad_filter=True,vad_parameters=dict(min_silence_duration_ms=400,threshold=.35),word_timestamps=True)
            print('##',n,'분리' if 'dm' in src else '원본','용어' if pr else '')
            for x in s: print(f'  {x.start:.2f}-{x.end:.2f} {x.text.strip()}')
