# İkinci El Araç Fiyatlarının XGBoost ile Tahmini ve Fiyat Notu

İkinci el araç ilanlarının fiyatını XGBoost ile tahmin eden veri madenciliği projesi. Kredi notuna benzer şekilde her ilana, benzer araçlara göre A (çok ucuz) ile E (çok pahalı) arasında bir fiyat notu verir.

## Çalıştırma (Windows)

- **Fiyat ekranı:** `baslat.bat` dosyasına çift tıkla. İlk seferde gerekli paketleri proje klasörüne kurar.
- **Analiz defteri:** `defteri_ac.bat` ile aç ya da yalnızca okumak için `arac_fiyat_analizi.html` dosyasını tarayıcıda aç. Defteri baştan çalıştırmak birkaç dakika sürer.

Projeyi başka bir bilgisayara verirken `.venv` klasörünü gönderme, orada yeniden kurulur. Bilgisayarda Python 3.11 veya üstü kurulu olmalı.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `arac_fiyat_analizi.ipynb` | Tüm analiz: temizleme, model karşılaştırma, XGBoost ayarı, test, açıklama, fiyat notu |
| `arac_fiyat_analizi.html` | Aynı defterin okunabilir kopyası |
| `arac.py` | Defter ile ekranın ortak kodu: temizleme, model, not |
| `uygulama.py` | Fiyat ekranı (Streamlit) |
| `model/` | Eğitilmiş XGBoost modeli ve not sınırları |
| `veri/` | Marka marka 9 CSV dosyası, toplam 99.187 ilan |

## Sonuçlar

Modelin görmediği 14.654 ilanda:

| Ölçüt | Değer |
|---|---|
| R² | 0,960 |
| Ortalama hata | 1.105 £ |
| Ortanca yüzde hata | %5,2 |

Aynı doğrulama verisinde ortalama hata: XGBoost 1.088 £, rastgele orman 1.201 £, karar ağacı 1.446 £, doğrusal regresyon 1.613 £.

## Veri kaynağı

*100,000 UK Used Car Data Set* (Aditya Desai, Kaggle): https://www.kaggle.com/datasets/adityadesai13/used-car-dataset-ford-and-mercedes

2020 İngiltere ilan fiyatlarıdır (sterlin). Sonuçlar bugüne ya da başka ülkelere doğrudan taşınamaz.
