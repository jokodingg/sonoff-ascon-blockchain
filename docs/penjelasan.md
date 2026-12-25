# Penjelasan untuk laporan dan presentasi

## Perjalanan satu data

1. Colokan membaca tegangan, arus, daya, dan status ON/OFF.
2. **Ascon-AEAD128** mengenkripsinya dan menambahkan *tag*, yaitu segel anti-ubah.
3. **MQTT** mengantar paket ke komputer. MQTT tidak perlu dipercaya karena isinya sudah tersegel.
4. Gateway memeriksa segel dan nomor paket, membuka isinya, lalu menandatangani catatannya.
5. Satu node menyusun blok, menghitung **Ascon-Hash256**, dan meminta persetujuan node lain.
6. Blok sah setelah minimal **2 dari 3 node** menandatangani. Setiap node menyimpan salinannya.

Data rutin dicatat tiap 30 detik; perubahan ON/OFF dicatat segera.

## Istilah

| Istilah | Arti sederhana |
|---|---|
| Hash | Sidik jari data. Data berubah sedikit, hasilnya berubah total |
| Blok | Satu halaman buku catatan |
| Rantai | Tiap halaman menyimpan sidik jari halaman sebelumnya |
| Node | Pemegang satu salinan buku |
| Konsensus | Aturan kapan halaman baru dianggap sah, di sini 2 dari 3 |
| Genesis | Blok pertama, di sini berisi kunci publik peserta |
| Nonce | Nomor sekali pakai, agar data yang sama terlihat berbeda saat dienkripsi |
| Replay | Mengirim ulang paket lama yang asli untuk menipu |

## Pertanyaan yang mungkin muncul

**Di mana blockchain-nya?**
Di `node.py` dan `rantai.py`. Tiga node menyimpan rantai blok yang sama di `data/node1` sampai `node3`.

**Apakah Ascon itu blockchain?**
Bukan. Ascon adalah kriptografi. Di sini dipakai dua kali: mengenkripsi MQTT dan membuat hash blok.

**Mengapa Ascon, bukan AES dan SHA-256?**
Ascon dipilih NIST sebagai standar kriptografi ringan untuk perangkat kecil (SP 800-232). Enkripsi dan
hash-nya memakai mesin permutasi yang sama. AES dan SHA-256 juga aman; ini soal kecocokan dengan perangkat IoT.

**Mengapa tidak pakai mining?**
Mining (proof of work) perlu jika siapa pun boleh ikut. Peserta kita sudah dikenal, jadi dipakai
persetujuan node berizin, mirip *proof of authority*. Lebih hemat dan cepat.

**Kalau satu node mati?** Dua node lain tetap berjalan. Node itu mengejar saat hidup lagi.

**Kalau data di satu node diubah?** Hash-nya tidak cocok, node itu berhenti ikut memilih, dan bisa
dipulihkan dari node lain. Menghitung ulang hash tidak cukup karena tanda tangan node lain tidak bisa dipalsukan.

**Mengapa tidak pakai database biasa?** Bisa, tetapi admin database bisa mengubah riwayat tanpa ketahuan.
Di sini perubahan perlu kunci dari minimal dua node dan kunci gateway.

**Apa kelemahannya?**
- Demo menjalankan tiga node di satu komputer. Agar benar-benar terpisah, pasang di tiga komputer.
- Sistem tahan satu node mati atau diubah datanya, bukan node yang sengaja curang. Itu perlu minimal 4 node.
- Gateway harus dipercaya. Blockchain menjaga data setelah dicatat, tidak membuktikan sensornya benar.
- Isi blok tidak dienkripsi, jadi node bisa membaca pemakaian listrik.
- Penyerang di jaringan tetap bisa memblokir pesan, walau tidak bisa membaca atau memalsukannya.
- Kunci Ascon tersimpan di memori colokan; orang yang membongkarnya bisa membacanya.

## Sumber

- [NIST SP 800-232](https://csrc.nist.gov/pubs/sp/800/232/final)
- [ascon-c](https://github.com/ascon/ascon-c), kode yang dipakai di firmware dan vektor ujinya
- [Firmware Liberator](https://github.com/adamsthws/firmware-liberator)
