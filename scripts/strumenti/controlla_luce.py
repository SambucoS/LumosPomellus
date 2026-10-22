import pandas as pd
l = pd.read_csv("processed/luce_celle.csv")
print(l.groupby("luce_qualita").luce_n_osservazioni.describe())
q1 = l[(l.luce_qualita == 1) & (l.luce_n_osservazioni > 3)]
print(q1.groupby(pd.cut(q1.lat_centro, [-90, 30, 45, 55, 60, 65, 90]), observed=True).size())