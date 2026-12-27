"""The final set: one module per sheet, in this order."""
from final_base import *
import importlib
SHEETS = []
for n in ('s_overview', 's_section', 's_explode', 's_shell', 's_body', 's_floor', 's_frame', 's_neck', 's_yoke', 's_face', 's_cover', 's_small', 's_screws', 's_plans', 's_headplan', 's_film', 's_true'):
    q = importlib.import_module(n); SHEETS += q.SHEETS if hasattr(q, 'SHEETS') else [q.SHEET]
