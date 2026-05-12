# Tugas 5 — Threading & REST API: Post Manager Desktop Application

## Deskripsi

Aplikasi desktop **Post Manager** yang dibangun menggunakan **PySide6** (Qt for Python) dengan implementasi **multi-threading** dan integrasi **REST API**. Aplikasi ini memungkinkan pengguna melakukan operasi CRUD (Create, Read, Update, Delete) terhadap data post melalui API `https://api.pahrul.my.id/api`.

---

## Fitur Utama

### CRUD Lengkap
| Operasi | HTTP Method | Endpoint |
|---------|-------------|----------|
| Baca semua post | GET | `/api/posts` |
| Baca detail post | GET | `/api/posts/{id}` |
| Tambah post baru | POST | `/api/posts` |
| Edit post | PUT | `/api/posts/{id}` |
| Hapus post | DELETE | `/api/posts/{id}` |

### Threading
Semua request HTTP dijalankan di **thread terpisah** menggunakan `QThread` agar UI tidak *freeze* saat menunggu respons API. Setiap operasi (GET, POST, PUT, DELETE) menggunakan class `ApiWorker` yang mewarisi `QThread`.

### Tampilan UI
- **Tabel post** dengan kolom: ID, Judul, Author, Slug, Status
- **Panel detail** yang menampilkan isi lengkap post beserta komentar
- **Progress bar** animasi saat request berlangsung
- **Status bar** dengan pesan sukses/error real-time
- **Form dialog** Add/Edit dengan validasi sisi klien dan server

### Error Handling
- Timeout setelah 15 detik
- Pesan error koneksi yang informatif
- Validasi form (client-side) sebelum request
- Handling error validasi server (HTTP 422)
- Toast notification untuk sukses/gagal

---

## Cara Menjalankan

### Prasyarat

```bash
pip install PySide6 requests
```

### Jalankan Aplikasi

```bash
python post_manager.py
```

---

## Struktur Kode

```
post_manager.py
├── WorkerSignals       # QObject untuk sinyal lintas thread
├── ApiWorker           # QThread — menjalankan HTTP request di background
├── PostFormDialog      # Dialog Add / Edit post
└── PostManagerWindow   # Jendela utama aplikasi
    ├── _load_posts()       # GET /api/posts
    ├── _load_detail()      # GET /api/posts/{id}
    ├── _open_add()         # POST /api/posts
    ├── _open_edit()        # PUT /api/posts/{id}
    └── _confirm_delete()   # DELETE /api/posts/{id}
```

---

## Screenshot

### Tampilan Utama — Daftar Post
![Tampilan Utama](tampilan_utama.png)

### Detail Post
![Detail Post](detail.png)

### Form Tambah Post
![Form Tambah](tambah.png)

### Form Edit Post
![Form Edit](edit.png)

### Konfirmasi Hapus
![Konfirmasi Hapus](hapus.png)

---