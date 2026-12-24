"""Araç fiyat tahmini ve fiyat notu ekranı. Çalıştırmak için baslat.bat dosyasına çift tıkla."""
import altair as alt
import pandas as pd
import streamlit as st

import arac
from arac import ETIKET, NOTLAR

RENK = {"A": "#0aac23", "B": "#7cc04b", "C": "#257de0", "D": "#f18a59", "E": "#dc3c3d"}


@st.cache_resource(show_spinner="Model yükleniyor...")
def hazirla():
    return arac.temizle(arac.ham_veri()), *arac.yukle()


def para(tutar):
    return f"£{tutar:,.0f}".replace(",", ".")


st.set_page_config(page_title="Araç fiyat notu", layout="wide")
st.title("Araç fiyat notu")
st.caption("İlan fiyatını benzer araçlarla karşılaştırır. Veri 2020 İngiltere ilanlarına ait, fiyatlar sterlin; bugünün Türkiye fiyatlarını göstermez.")
df, model, sinirlar = hazirla()

sol, sag = st.columns([5, 6], gap="large")
with sol:
    st.subheader("Araç bilgileri")
    a, b = st.columns(2)
    markalar = sorted(df["marka"].unique())
    marka = a.selectbox("Marka", markalar, index=markalar.index("Volkswagen"))
    modeller = df.loc[df["marka"] == marka, "arac"].astype(str).value_counts().index.tolist()  # en çok ilanı olan başta
    ad = b.selectbox("Model", modeller, format_func=lambda x: x.removeprefix(marka).strip())
    ayni = df[df["arac"] == ad]
    # seçenekler yalnızca bu modelin ilanlarında geçen değerlerden oluşur
    a, b = st.columns(2)
    yakit = a.selectbox(ETIKET["yakit"], ayni["yakit"].astype(str).value_counts().index)
    ayni = ayni[ayni["yakit"] == yakit]
    vites = b.selectbox(ETIKET["vites"], ayni["vites"].astype(str).value_counts().index)
    ayni = ayni[ayni["vites"] == vites]
    a, b = st.columns(2)
    motorlar = [f"{x:.1f}" for x in ayni["motor"].dropna().value_counts().index] or ["Bilinmiyor"]
    motor_secim = a.selectbox(ETIKET["motor"], motorlar)
    motor = None if motor_secim == "Bilinmiyor" else float(motor_secim)
    if motor is not None:
        ayni = ayni[ayni["motor"] == motor]
    yil = b.number_input("Model yılı", 2000, arac.ILAN_YILI, arac.ILAN_YILI - int(ayni["yas"].median()))
    a, b = st.columns(2)
    km = a.number_input("Kilometre", 0, 500000, int(round(ayni["km"].median(), -3)), step=5000)
    olagan = ayni["tuketim"].median()
    tuketim = b.number_input(ETIKET["tuketim"], 0.5, 18.0, float(round(olagan, 1)) if pd.notna(olagan) else 5.5, step=0.1)

girdi = pd.DataFrame([{"yas": arac.ILAN_YILI - yil, "km": float(km), "motor": motor, "tuketim": tuketim,
                       "arac": ad, "vites": vites, "yakit": yakit}]).astype({"motor": float})
for sutun in arac.KATEGORIK:
    girdi[sutun] = pd.Categorical(girdi[sutun], categories=df[sutun].cat.categories)
beklenen = float(arac.tahmin(model, girdi)[0])

with sol:
    ilan = st.number_input("İlan fiyatı (£)", 100, 200000, int(round(beklenen, -2)), step=100,
                           key=f"ilan-{ad}-{yakit}-{vites}-{motor}-{yil}-{km}-{tuketim}")

harf = arac.not_ver([ilan], [beklenen], girdi["yas"], sinirlar).iloc[0]
sinir = sinirlar.loc[arac.yas_grubu(girdi["yas"]).iloc[0]] * beklenen

with sag:
    st.subheader("Sonuç")
    a, b, c = st.columns(3)
    a.metric("Tahmini fiyat", para(beklenen))
    b.metric("İlan fiyatı", para(ilan), f"{(ilan / beklenen - 1) * 100:+.0f}% tahmine göre", delta_color="off")
    c.metric("Fiyat notu", f"{harf} · {NOTLAR[harf][0]}")

    alt_uc, ust_uc = min(sinir[0.1] * 0.8, ilan * 0.95), max(sinir[0.9] * 1.2, ilan * 1.05)
    kenar = [alt_uc, *sinir, ust_uc]
    bant = pd.DataFrame({"not": list(NOTLAR), "bas": kenar[:-1], "son": kenar[1:]})
    bant["orta"] = (bant["bas"] + bant["son"]) / 2
    x = alt.X("bas:Q", title="Fiyat (£), siyah çizgi ilan fiyatı", scale=alt.Scale(domain=[alt_uc, ust_uc], nice=False), 
              axis=alt.Axis(grid=False, tickCount=8, labelExpr="datum.value / 1000 + ' bin'"))
    serit = alt.Chart(bant).mark_bar(height=26, stroke="white", strokeWidth=2).encode(
        x=x, x2="son:Q", color=alt.Color("not:N", legend=None, scale=alt.Scale(domain=list(RENK), range=list(RENK.values()))))
    harfler = alt.Chart(bant).mark_text(color="white", fontWeight="bold", fontSize=13).encode(x="orta:Q", text="not:N")
    cizgi = alt.Chart(pd.DataFrame({"f": [ilan]})).mark_tick(color="#191919", thickness=5, size=34).encode(x="f:Q")
    st.altair_chart((serit + harfler + cizgi).properties(height=90))
    st.write(f"Benzer araçlar için normal aralık (C notu): **{para(sinir[0.3])} - {para(sinir[0.7])}**.")
    if harf == "A":
        st.warning("Çok ucuz fiyatın nedeni modelin göremediği bir hasar ya da kusur olabilir. İlan sahibine sor.")
    if len(ayni) < 30:
        st.info(f"Bu donanımda yalnızca {len(ayni)} ilan var, tahmin daha belirsiz.")

    st.markdown("**Tahmin nasıl oluştu?** (ortalama bir araca göre)")
    etki, _ = arac.fiyat_etkileri(model, girdi)
    deger = {**girdi.iloc[0].to_dict(), "km": f"{km:,}".replace(",", ".")}
    if motor is None:
        deger["motor"] = "Bilinmiyor"
    e = etki.iloc[0].sort_values(key=abs, ascending=False)
    tablo = pd.DataFrame({"ozellik": [f"{ETIKET[o]}: {deger[o]}" for o in e.index], "etki": e.values,
                          "yazi": [f"%{v:+.0f}" for v in e], "yon": ["Fiyatı artırıyor" if v > 0 else "Fiyatı düşürüyor" for v in e]})
    st.altair_chart(alt.Chart(tablo).mark_bar(size=16).encode(
        x=alt.X("etki:Q", title="Fiyata etkisi (%)", axis=alt.Axis(grid=False)),
        y=alt.Y("ozellik:N", sort=tablo["ozellik"].tolist(), title=None, axis=alt.Axis(labelLimit=300, labelOverlap=False)),
        color=alt.Color("yon:N", title=None, legend=alt.Legend(orient="top"),
                        scale=alt.Scale(domain=["Fiyatı artırıyor", "Fiyatı düşürüyor"], range=["#257de0", "#f47230"])),
        tooltip=[alt.Tooltip("ozellik", title="Özellik"), alt.Tooltip("yazi", title="Etki")]).properties(height=300))
