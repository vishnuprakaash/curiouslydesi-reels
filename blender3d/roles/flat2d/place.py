"""Text-safe placement of a role character on a 1080x1920 reel frame, using the shared gate zones."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..','pipeline'))
import gate
Z=gate.LAYOUTS['portrait']
def boxes(): return [Z[k] for k in ('handle','hook','headline','captions')]
def hits(box):
    x0,y0,x1,y1=box
    return [k for k in ('handle','hook','headline','captions') if not (x1<=Z[k][0] or x0>=Z[k][2] or y1<=Z[k][1] or y0>=Z[k][3])]
def below_captions(h_px):
    """feet y and scale for a figure of visible height h_px standing under the captions (above the platform's bottom UI ~1790)"""
    return 1790
