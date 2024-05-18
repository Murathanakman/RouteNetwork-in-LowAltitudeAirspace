# Dosya isimlerini tanımla
x_file_path = 'x.txt'
y_file_path = 'y.txt'
output_file_path = 'updated_y.txt'

# Başlangıç ID değeri
start_id = 1475

# Dosyaları aç
with open(x_file_path, 'r') as x_file, open(y_file_path, 'r') as y_file, open(output_file_path, 'w') as output_file:
    # Her iki dosyadaki satırları eş zamanlı olarak oku
    for x_line, y_line in zip(x_file, y_file):
        # Satırları boşluklara göre ayır
        x_elements = x_line.strip().split()
        y_elements = y_line.strip().split()

        # X dosyasının son elemanını Y dosyasının sonuna ekle
        y_elements.append(x_elements[-1])

        # ID değerini ve güncellenmiş Y satırını oluştur
        updated_y_line = '{} {}'.format(start_id, ' '.join(y_elements))

        # Çıktı dosyasına yaz ve ID değerini artır
        output_file.write(updated_y_line + '\n')
        start_id += 1

print("Y dosyası güncellendi ve '{}' olarak kaydedildi.".format(output_file_path))