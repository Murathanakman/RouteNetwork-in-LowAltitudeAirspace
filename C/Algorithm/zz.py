import pandas as pd
import glob

# Dosya isimlerinin bulunduğu pattern
pattern = 'edge_frequencies_*.txt'

# Pattern ile eşleşen tüm dosyaları bulma
dosya_listesi = glob.glob(pattern)

# Tüm dosyalardaki ikinci sütunların toplamını hesaplamak için bir değişken
genel_toplam = 0

# Her bir dosyayı okuyup ikinci sütun değerlerini toplama
for dosya in dosya_listesi:
    data = pd.read_csv(dosya, header=None, delim_whitespace=True)
    toplam = data[1].sum()
    genel_toplam += toplam

# Genel toplamı ekrana yazdırma
print(f"Tüm dosyaların ikinci sütunlarındaki değerlerin toplamı: {genel_toplam}")