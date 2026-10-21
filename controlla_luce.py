import pandas as pd

p = pd.read_csv("processed/luce_celle.parziale.csv")
c = pd.read_csv("processed/luce_celle.csv", usecols=["cella_id", "anno", "lat_centro", "lon_centro"])
x = p.merge(c, on=["cella_id", "anno"])

print(p.luce_stato.value_counts())
print(x.sort_values("luce_nw_cm2_sr", ascending=False).head(10)
        [["cella_id", "anno", "lat_centro", "lon_centro", "luce_nw_cm2_sr"]])