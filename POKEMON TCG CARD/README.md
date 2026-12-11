# DECKMIND

**Agen AI untuk arena kartu.** Proyek portofolio Reinforcement Learning yang melatih agen Q-Learning untuk memilih strategi di setiap giliran permainan kartu strategi, di atas simulator pertandingan yang dibangun dari katalog 1.267 kartu.

Demo langsung ada di [isi tautan Streamlit setelah deploy].

---

## Ringkasan

Katalog kartu hanya berisi statistik kartu dan tidak punya label menang atau kalah, jadi supervised learning tidak bisa dipakai langsung. Proyek ini menyelesaikannya dengan tiga langkah.

1. Membersihkan katalog menjadi tabel kartu dan tabel serangan.
2. Membangun simulator pertandingan sebagai lingkungan belajar.
3. Melatih satu agen Reinforcement Learning, lalu mengevaluasinya terhadap baseline dengan margin kesalahan statistik.

Hanya ada **satu model**, yaitu Q-Learning. Deck builder, heuristik, dan baseline lain berupa aturan, bukan model ML.

## Hasil utama

Win rate melawan lawan heuristik pada 64 pasang deck (delapan elemen saling berhadapan, pemain pertama bergantian, margin kesalahan 95 persen sekitar 0,027).

| Strategi | Deck manual | Deck yang tidak dilihat saat latihan |
|---|---|---|
| Acak | 0,491 | 0,520 |
| Heuristik (cermin) | 0,512 | 0,516 |
| Selalu Setup | 0,457 | 0,428 |
| Selalu Aggro | 0,552 | 0,575 |
| **Q-Learning** | **0,543** | **0,543** |

Cara membaca hasilnya.

- Agen **lebih baik daripada strategi acak** secara statistik.
- Agen **setara dengan strategi sederhana "Selalu Aggro"**, karena selisihnya masih dalam margin kesalahan. Di simulator ini strategi paling sederhana sudah hampir optimal, dan hasil ini dilaporkan apa adanya.
- Win rate agen tidak turun pada deck baru, jadi agen tidak sekadar menghafal delapan deck latihan.

![Win rate agen dibanding baseline](figures/rl_02_evaluation.png)

![Kurva belajar Q-Learning](figures/rl_01_learning_curve.png)

## Temuan yang layak dicatat

**Hipotesis Weakness ditolak.** Dari EDA, Weakness paling umum ada pada Fire dan Fighting, sehingga muncul dugaan bahwa deck bertipe itu kuat karena sering mendapat bonus dua kali lipat. Saat efek Weakness dimatikan, peringkat elemen hampir tidak berubah (korelasi peringkat Spearman 0,98). Peringkat akhirnya, Psychic terkuat dengan rata rata win rate 0,746 dan Fighting terlemah dengan 0,339.

![Round robin antar elemen](figures/eval_01_round_robin.png)

**Perbaikan bug mengubah kesimpulan.** Versi awal simulator memasangkan damage terkuat dengan biaya energi termurah, dan menghasilkan deck Fighting yang tampak menang sekitar 80 persen. Setelah pasangan damage dan biaya dibuat konsisten, ditambah aturan giliran pertama dan pengaman deck habis, kesimpulan itu hilang. Karena itu simulator divalidasi secara terpisah sebelum dipakai (lihat bagian metodologi).

**Hasil tuning sebagian adalah noise.** Delapan konfigurasi dicoba (desain situasi, reward shaping, learning rate). Selisih win rate terbesar antar konfigurasi hanya sekitar 1,2 kali margin kesalahannya, jadi konfigurasi terbaik tidak boleh dianggap pasti unggul.

## Isi aplikasi

| Halaman | Isi |
|---|---|
| Beranda | Dashboard ringkas, kartu KPI, dan temuan utama yang ditulis otomatis dari artefak |
| Jelajah Kartu | Tiga tab EDA (gambaran, elemen, kekuatan) ditambah tab pencari kartu dengan filter dan unduh CSV |
| Bengkel Deck | Tiga cara membangun deck 60 kartu, pemeriksa keabsahan, analisis, dan uji cepat melawan semua elemen |
| Arena | Adu dua deck dengan strategi bebas, hasil statistik, dan fitur Intip keputusan yang menampilkan nilai Q agen di setiap giliran |
| Rapor Agen | Nilai akhir, heatmap antar elemen, uji Weakness, isi otak agen, tuning, dan batasan |

Tampilan bergaya neo brutalism dengan palet analogous kuning sampai merah oranye. Font yang dipakai Archivo Black, Space Grotesk, dan Space Mono.

## Sumber data

Data berasal dari halaman Data kompetisi **The Pokémon Company PTCG AI Battle Challenge Strategy** di Kaggle, yang beralamat di `kaggle.com/competitions/pokemon-tcg-ai-battle-challenge-strategy/data`. Paket data kompetisi berisi 8 file berformat csv dan pdf dengan ukuran total sekitar 641 MB, yaitu metadata kartu, nama kartu, informasi set rilisan, dan gambar rujukan. Tersedia versi Inggris dan Jepang yang isinya sama kecuali bahasa nama dan deskripsi kartu.

Proyek ini hanya memakai versi Inggris, yaitu `EN_Card_Data.csv`. Daftar ID kartu berformat PDF tidak dipakai untuk pemodelan, dan gambar kartu sengaja tidak dipakai.

Lisensi data mengikuti aturan kompetisi (halaman data mencantumkan Subject to Competition Rules). Karena itu ada dua hal yang perlu diperhatikan.

- File data mentah tidak disertakan di repositori. Unduh sendiri dari Kaggle setelah menyetujui aturan kompetisi.
- Folder `artifacts/` berisi hasil olahan yang diturunkan dari data tersebut. Periksa aturan kompetisi sebelum membagikannya ulang di luar keperluan portofolio.

Agar file mentah tidak ikut ter-push, tambahkan baris berikut ke `.gitignore`.

```
EN_Card_Data.csv
EN Card Data.csv
*.pdf
```

## Struktur folder

```
.
├── app.py                     beranda dan dashboard
├── pages/
│   ├── 1_EDA.py
│   ├── 2_Deck_Builder.py
│   ├── 3_Matchup_Simulator.py
│   └── 4_Agent_Performance.py
├── src/
│   ├── data_prep.py           cleaning dan feature engineering
│   ├── simulator.py           lingkungan pertandingan
│   ├── deck_builder.py        deck rumus, deck acak, variasi deck
│   ├── agent.py               baseline policy dan Q-Learning
│   ├── charts.py              grafik bergaya neo brutalism
│   └── ui.py                  komponen tampilan dan pemuat data
├── artifacts/                 hasil notebook yang dibaca aplikasi
├── figures/                   grafik untuk README dan presentasi
├── tests/
│   ├── check_against_notebook.py
│   └── check_pages.py
├── .streamlit/config.toml
├── POKEMON_TCG_RL.ipynb       notebook utama
├── requirements.txt
└── README.md
```

Folder `artifacts/` wajib ikut di repositori karena dibaca langsung oleh aplikasi. Folder `figures/` hanya dipakai untuk dokumentasi.

## Cara menjalankan

Aplikasi membutuhkan Python 3.10 atau lebih baru.

```bash
pip install -r requirements.txt
streamlit run app.py
```

Aplikasi berjalan dari hasil olahan di `artifacts/`, jadi file data mentah tidak diperlukan.

### Melatih ulang dari notebook

Notebook membutuhkan `EN_Card_Data.csv` yang diunduh dari halaman data Kaggle (lihat Sumber data) dan diletakkan di folder yang sama. Nama berspasi juga dikenali. Di komputer sendiri tambahkan paket berikut, sedangkan di Google Colab semuanya sudah tersedia.

```bash
pip install seaborn scipy jupyter
```

Buka `POKEMON_TCG_RL.ipynb`, pilih Restart and Run All dengan `FAST_MODE = False`. Prosesnya sekitar dua menit dan menghasilkan ulang seluruh isi `artifacts/` dan `figures/`. Untuk uji cepat, ubah `FAST_MODE = True`. Karena itu mengecilkan jumlah simulasi, hasilnya tidak boleh dipakai untuk laporan.

Jika ingin mengulang tahap cleaning saja dari terminal.

```bash
python -m src.data_prep EN_Card_Data.csv --out artifacts
```

## Pengujian dan reproduksibilitas

Semua hasil dapat direproduksi dengan seed tetap dan urutan pengurutan yang deterministik. Hal ini penting karena versi awal deck builder memberi hasil berbeda di komputer berbeda akibat urutan kartu bernilai sama, dan bug itu ditemukan lewat pengujian di bawah.

```bash
python -m tests.check_against_notebook EN_Card_Data.csv
python -m tests.check_pages
```

- `check_against_notebook` memastikan modul `src/` menghasilkan data, deck, evaluasi baseline, dan Q-table yang identik dengan artefak notebook. Ia juga memastikan deck tidak bergantung pada urutan baris data.
- `check_pages` menjalankan semua halaman dengan Streamlit tiruan pada berbagai skenario, lalu memeriksa error, tautan halaman, dan aturan penulisan teks.

## Metodologi singkat

Kerangka kerja mengikuti CRISP-DM dengan satu tahap tambahan, yaitu pembuatan lingkungan simulasi.

**Data.** Katalog kartu versi bahasa Inggris dari kompetisi Kaggle (lihat Sumber data), dengan 2.022 baris untuk 1.267 kartu unik dan 1.096 nama kartu. Isinya 1.056 Pokémon, 191 Trainer, dan 20 Energy. Satu kartu bisa punya beberapa baris karena satu baris mewakili satu serangan atau ability. Nilai kosong pada HP, Weakness, dan Cost umumnya bukan data hilang, melainkan tidak berlaku untuk kartu Trainer dan Energy.

**Simulator.** Memodelkan Prize (satu, dua untuk ex, tiga untuk Mega ex), Weakness dua kali lipat, Resistance, evolusi, retreat, serta efek Trainer berupa draw, search, akselerasi energi, heal, switch, dan gust. Pemain pertama tidak draw, tidak memakai Supporter, dan tidak menyerang di giliran pertamanya. Validasi sebelum dipakai.

- Deck rumus menang sekitar 94 sampai 95 persen melawan deck acak elemen yang sama.
- Pertandingan seri hampir tidak terjadi dan sekitar 90 persen berakhir karena semua Prize diambil.
- Pemain pertama menang sekitar 56 persen dari 6.000 pertandingan (margin 1,3 poin).
- Kecepatan sekitar 2.000 pertandingan per detik.

**Agen.** Setiap giliran agen memilih satu dari tiga strategi, yaitu Aggro, Setup, atau Defensive. Situasi papan dirangkum menjadi delapan fitur (bisa menyerang, HP aktif, ukuran bench, bench siap, selisih Prize, ancaman KO, peluang KO, fase permainan) dengan 1.296 kombinasi, dan 486 di antaranya dipelajari. Reward berupa plus satu untuk menang dan minus satu untuk kalah, ditambah shaping 0,6 kali perubahan selisih Prize. Latihan memakai 20.000 episode melawan lawan heuristik, dengan separuh deck berupa variasi deck rumus agar agen tidak menghafal.

**Evaluasi.** Agen dibandingkan dengan empat baseline aturan pada 64 pasang deck, dengan pemain pertama bergantian dan margin kesalahan 95 persen. Pemilihan konfigurasi tuning memakai seed evaluasi berbeda dari evaluasi akhir supaya tidak bias optimistik.

## Batasan

1. **Simulator disederhanakan.** Tipe energi hanya dihitung sebagai jumlah, Tool dan Stadium tidak dimodelkan, efek tambahan serangan diabaikan, dan damage dengan tanda kali memakai asumsi pengali dua.
2. **Agen memilih strategi makro.** Agen tidak memilih kartu atau target serangan tertentu.
3. **Lawan latihan hanya heuristik.** Performa melawan gaya bermain lain belum diuji.
4. **Bukan meta kompetitif.** Hasil antar elemen mencerminkan simulator dan deck builder ini, bukan turnamen sungguhan.
5. **Agen dekat dengan baseline.** Klaim kecerdasan agen perlu disampaikan hati hati.
6. **Dragon dan Colorless** tidak dibuat sebagai deck tersendiri.

## Pengembangan lanjutan

- Memperkaya aksi agar bisa memilih kartu dan target, bukan hanya strategi.
- Melatih agen dengan self play agar tidak bergantung pada satu jenis lawan.
- Menambahkan tipe energi dan efek serangan ke simulator.
- Mode permainan interaktif antara pengguna dan agen.

## Atribusi dan penafian

Proyek penggemar non komersial untuk tujuan belajar. Data kartu bersumber dari kompetisi PTCG AI Battle Challenge Strategy di Kaggle dan tunduk pada aturan kompetisi tersebut. Pokémon dan nama kartunya adalah merek dagang pemiliknya, dan proyek ini tidak berafiliasi dengan mereka. Gambar kartu resmi sengaja tidak dipakai.

## Kontak

Dibuat oleh [isi namamu]. Terhubung lewat [isi tautan LinkedIn] atau [isi tautan GitHub].
