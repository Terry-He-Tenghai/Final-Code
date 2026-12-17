from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from analyze_sync import measure,np
import librosa
for sr in [44100,48000]:
    t=np.arange(2*sr)/sr
    x=np.column_stack([.1*np.sin(2*np.pi*f*t) for f in (440,880)])
    a=measure(x,sr,librosa); b=measure(x,sr)
    assert abs(a['centroid_hz']-b['centroid_hz'])<1 and abs(a['rms']-.1/np.sqrt(2))<1e-6
    assert measure(x*0,sr,librosa)['digital_silence']==1
print('Librosa',librosa.__version__,'stereo sync analysis passed')
