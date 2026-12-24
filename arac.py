"""Defter ve ekranın ortak kodu: veri temizleme, XGBoost modeli ve fiyat notu."""
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.model_selection import train_test_split

KLASOR = Path(__file__).parent
SINIR_YOLU = KLASOR / "model" / "not_sinirlari.csv"
MODEL_YOLU = KLASOR / "model" / "fiyat_modeli.ubj"
SEED = 42
ILAN_YILI = 2020  # ilanların toplandığı yıl

MARKALAR = {"audi": "Audi", "bmw": "BMW", "ford": "Ford", "hyundi": "Hyundai", "merc": "Mercedes", "skoda": "Skoda",
            "toyota": "Toyota", "vauxhall": "Vauxhall (Opel)", "vw": "Volkswagen"}
VITES = {"Manual": "Manuel", "Automatic": "Otomatik", "Semi-Auto": "Yarı otomatik", "Other": "Diğer"}
YAKIT = {"Petrol": "Benzin", "Diesel": "Dizel", "Hybrid": "Hibrit", "Electric": "Elektrik", "Other": "Diğer"}

SAYISAL = ["yas", "km", "motor", "tuketim"]
KATEGORIK = ["arac", "vites", "yakit"]
OZELLIKLER = SAYISAL + KATEGORIK
ETIKET = {"yas": "Yaş", "km": "Kilometre", "motor": "Motor hacmi (L)", "tuketim": "Yakıt tüketimi (L/100 km)",
          "arac": "Marka ve model", "vites": "Vites", "yakit": "Yakıt"}

# Hata payı yaşa göre değiştiği için sınırlar her yaş grubunda ayrı hesaplanır
YAS_GRUPLARI = {"0-1 yaş": 1, "2-3 yaş": 3, "4-6 yaş": 6, "7 yaş ve üstü": 99}
YUZDELIKLER = [0.1, 0.3, 0.7, 0.9]
# not: (açıklama, bu notu alması beklenen ilan yüzdesi)
NOTLAR = {"A": ("Çok ucuz", 10), "B": ("Ucuz", 20), "C": ("Normal", 40), "D": ("Pahalı", 20), "E": ("Çok pahalı", 10)}


def ham_veri():
    """Marka marka ayrılmış CSV dosyalarını hiç değiştirmeden birleştirir."""
    parcalar = []
    for dosya, marka in MARKALAR.items():
        parca = pd.read_csv(KLASOR / "veri" / f"{dosya}.csv").rename(columns={"tax(£)": "tax"})
        parcalar.append(parca.assign(marka=marka))
    return pd.concat(parcalar, ignore_index=True)


def temizle(ham):
    """Yinelenen ve hatalı satırları atar, birimleri çevirir, Türkçe adlı tablo döndürür."""
    d = ham.drop_duplicates()
    d = d[d["year"].between(2000, ILAN_YILI)]
    df = pd.DataFrame({
        "marka": d["marka"],
        "arac": d["marka"] + " " + d["model"].str.strip(),
        "yas": ILAN_YILI - d["year"],
        "km": (d["mileage"] * 1.609).round(),
        # 0 litre motor ve 15 mpg altı tüketim kayıt hatası: boş bırakılır, XGBoost eksik değerle çalışabilir
        "motor": d["engineSize"].where(d["engineSize"] > 0),
        "tuketim": (282.48 / d["mpg"].where(d["mpg"] >= 15)).round(2),
        "vites": d["transmission"].map(VITES),
        "yakit": d["fuelType"].map(YAKIT),
        "fiyat": d["price"],
    }).reset_index(drop=True)
    for sutun in KATEGORIK:
        df[sutun] = pd.Categorical(df[sutun], categories=sorted(df[sutun].unique()))
    return df


def bol(df):
    """%70 eğitim, %15 doğrulama (ayar ve erken durdurma), %15 test (yalnızca en sonda)."""
    gecici, test = train_test_split(df, test_size=0.15, random_state=SEED)
    egitim, dogrulama = train_test_split(gecici, test_size=0.15 / 0.85, random_state=SEED)
    return egitim, dogrulama, test


def xgb_kur(**ayar):
    varsayilan = dict(n_estimators=3000, learning_rate=0.05, max_depth=7, subsample=0.8, colsample_bytree=0.7,
                      enable_categorical=True, early_stopping_rounds=50, random_state=SEED, n_jobs=-1)
    return xgb.XGBRegressor(**{**varsayilan, **ayar})


def egit(model, egitim, dogrulama):
    """Fiyatın logaritmasını öğrenir; doğrulama hatası 50 tur iyileşmezse durur."""
    return model.fit(egitim[OZELLIKLER], np.log(egitim["fiyat"]), verbose=False,
                     eval_set=[(egitim[OZELLIKLER], np.log(egitim["fiyat"])),
                               (dogrulama[OZELLIKLER], np.log(dogrulama["fiyat"]))])


def tahmin(model, X):
    """Tahmini fiyat (sterlin)."""
    return np.exp(model.predict(X[OZELLIKLER]))


def yas_grubu(yas):
    return pd.cut(yas, [-1, *YAS_GRUPLARI.values()], labels=list(YAS_GRUPLARI)).astype(str)


def not_sinirlari(model, dogrulama):
    """Not sınırları: doğrulama ilanlarında (ilan fiyatı / tahmini fiyat) oranının yüzdelikleri."""
    oran = dogrulama["fiyat"] / tahmin(model, dogrulama)
    return oran.groupby(yas_grubu(dogrulama["yas"])).quantile(YUZDELIKLER).unstack().loc[list(YAS_GRUPLARI)]


def not_ver(fiyat, beklenen, yas, sinirlar):
    """A (çok ucuz) ... E (çok pahalı): ilan fiyatı, benzer araçların olağan aralığının neresinde?"""
    oran = np.asarray(fiyat, dtype=float) / np.asarray(beklenen, dtype=float)
    sinir = sinirlar.loc[yas_grubu(yas)].to_numpy()
    return pd.Series(np.array(list(NOTLAR))[(oran[:, None] > sinir).sum(axis=1)], index=yas.index)


def fiyat_etkileri(model, X):
    """Her özelliğin tahmini fiyatı yüzde kaç değiştirdiği (XGBoost'un kendi SHAP hesabı).

    Etkiler çarpılarak birleşir: taban fiyat x (1 + etki1) x (1 + etki2) ... = tahmini fiyat.
    """
    matris = xgb.DMatrix(X[OZELLIKLER], enable_categorical=True)
    agaclar = model.get_booster()
    # erken durdurulan modelde yalnızca en iyi noktaya kadarki ağaçlar kullanılır
    tur = int(agaclar.attr("best_iteration") or agaclar.num_boosted_rounds() - 1) + 1
    katki = agaclar.predict(matris, pred_contribs=True, iteration_range=(0, tur))
    etki = pd.DataFrame((np.exp(katki[:, :-1]) - 1) * 100, columns=OZELLIKLER, index=X.index)
    return etki, float(np.exp(katki[0, -1]))


def kaydet(model, sinirlar):
    MODEL_YOLU.parent.mkdir(exist_ok=True)
    model.get_booster()[:model.best_iteration + 1].save_model(MODEL_YOLU)  # erken durdurmadan sonraki ağaçlar atılır
    sinirlar.to_csv(SINIR_YOLU)


def yukle():
    model = xgb.XGBRegressor(enable_categorical=True)
    model.load_model(MODEL_YOLU)
    sinirlar = pd.read_csv(SINIR_YOLU, index_col=0)
    return model, sinirlar.set_axis(YUZDELIKLER, axis=1)
