"""Run: python test_file_ingest.py — new-file detection tests."""
import io, pandas as pd
from file_ingest import detect_subscribers_file
df, r = detect_subscribers_file(open('data/subscribers_by_operator.csv','rb').read(), 'bundled.csv')
assert r['rows'] == 8 and r['periods'][-1] == 'Sep 2026'
rows = [["BTRC title","","","",""],["Month","GP","Robi","Banglalink","Teletalk"],
        ["December 2025","84,100,000","58,200,000","38,900,000","6,500,000"],
        ["31/03/2026","85.1","59.0","39.4","6.6"]]
buf = io.BytesIO(); pd.DataFrame(rows).to_excel(buf, index=False, header=False)
df, r = detect_subscribers_file(buf.getvalue(), 'btrc.xlsx')
assert r['header_row'] == 2 and abs(df.iloc[1]['total_mn'] - 190.1) < 1e-6
try:
    detect_subscribers_file(b"a,b\n1,2\n", 'x.csv'); raise AssertionError('should fail')
except ValueError:
    pass
print('test_file_ingest: all pass')
