import pandas as pd
import glob
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# Dosya isimlerinin bulunduğu pattern
pattern = 'edge_usage_count_*.txt'

# Pattern ile eşleşen tüm dosyaları bulma
dosya_listesi = glob.glob(pattern)

# Alt grafiklerin sayısını belirleme
num_files = len(dosya_listesi)

# Alt grafik oluşturma
fig = make_subplots(rows=num_files, cols=1, subplot_titles=dosya_listesi)

# Her dosya için bar chart oluşturma
for i, dosya in enumerate(dosya_listesi):
    # Dosyayı okuma
    data = pd.read_csv(dosya, header=None, delim_whitespace=True)
    
    # Sütunları adlandırma
    data.columns = ['Edge_ID', 'Usage_Count', 'Percentage']
    
    # Yüzdelik değerlerden '%' işaretini kaldırıp sayısal değere dönüştürme
    data['Percentage'] = data['Percentage'].str.rstrip('%').astype('float')
    
    # Veriyi yüzdelik değerlere göre sıralama (artan şekilde)
    data = data.sort_values(by='Percentage')
    
    # Bar chart oluşturma
    bar = go.Bar(x=data['Edge_ID'], y=data['Percentage'], name=dosya, marker=dict(line=dict(width=2, color='DarkSlateGrey')))
    
    # Bar chart'ı alt grafiklere ekleme
    fig.add_trace(bar, row=i+1, col=1)
    
    # X ve Y eksen etiketlerini ekleme
    fig.update_xaxes(title_text='Edge ID', row=i+1, col=1)
    fig.update_yaxes(title_text='Kullanım Yüzdesi', row=i+1, col=1)

# Genel başlık ekleme
fig.update_layout(height=300*num_files, width=1000, title_text="Edge Kullanım Yüzdeleri", showlegend=False)

# Grafikleri gösterme
fig.show()
  