# Oracle Free Batam

Workflow GitHub Actions ini mencoba membuat server Always Free Ampere A1 (`VM.Standard.A1.Flex`) di region Batam (`ap-batam-1`) tiap 30 menit, sampai kapasitasnya tersedia. Begitu berhasil, workflow membuat issue berisi IP servernya lalu mematikan dirinya sendiri, jadi tidak akan pernah membuat server kedua.

Ukuran default: **2 OCPU, 12 GB RAM, boot volume 50 GB**. Ini batas Always Free A1 yang berlaku sekarang menurut [dokumentasi Oracle](https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm) (1.500 OCPU-jam dan 9.000 GB-jam per bulan).

## Penting: home region harus Batam

Resource Always Free hanya bisa dibuat di **home region** akunmu. Cek di Oracle Cloud Console, pojok kanan atas (menu region): region yang bertanda *Home* harus **Indonesia North (Batam)**. Home region tidak bisa diganti setelah akun dibuat. Kalau home region-mu bukan Batam, isi secret `OCI_REGION` dengan identifier home region-mu (misalnya `ap-singapore-1`).

## Langkah 1: Buat API key Oracle

1. Login ke Oracle Cloud Console.
2. Klik ikon profil (kanan atas) > **My profile**.
3. Di bagian **Resources**, pilih **API keys** > **Add API key**.
4. Pilih **Generate API key pair**, lalu klik **Download private key** (file `.pem`). Simpan baik-baik dan jangan dibagikan ke siapa pun.
5. Klik **Add**. Oracle menampilkan *Configuration file preview* berisi `user`, `fingerprint`, `tenancy`, dan `region`. Salin nilai-nilai itu, kamu butuh untuk secret di bawah.

## Langkah 2: Siapkan jaringan (VCN dan subnet)

Kalau belum punya VCN:

1. Menu ☰ > **Networking** > **Virtual cloud networks**.
2. Klik **Start VCN Wizard** > **Create VCN with Internet Connectivity**, lalu ikuti sampai selesai.
3. Buka VCN yang baru dibuat > **Subnets** > pilih **public subnet** > salin **OCID**-nya. Ini untuk `OCI_SUBNET_OCID`.

## Langkah 3: Siapkan SSH key

Di laptop, jalankan:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/oracle_batam
```

Isi file `~/.ssh/oracle_batam.pub` (satu baris, diawali `ssh-ed25519`) adalah nilai `OCI_SSH_PUBLIC_KEY`. File tanpa `.pub` adalah kunci privat untuk login nanti, jangan diunggah ke mana pun.

## Langkah 4: Tambahkan secret di GitHub

Di repo ini: **Settings** > **Secrets and variables** > **Actions** > **New repository secret**. Tambahkan satu per satu:

| Nama secret | Isi | Wajib? |
|---|---|---|
| `OCI_USER_OCID` | nilai `user` dari Langkah 1 (diawali `ocid1.user.`) | Ya |
| `OCI_TENANCY_OCID` | nilai `tenancy` dari Langkah 1 (diawali `ocid1.tenancy.`) | Ya |
| `OCI_FINGERPRINT` | nilai `fingerprint` dari Langkah 1 | Ya |
| `OCI_PRIVATE_KEY` | seluruh isi file `.pem`, termasuk baris `-----BEGIN PRIVATE KEY-----` dan `-----END PRIVATE KEY-----` | Ya |
| `OCI_SUBNET_OCID` | OCID public subnet dari Langkah 2 | Ya |
| `OCI_SSH_PUBLIC_KEY` | isi file `.pub` dari Langkah 3 | Ya |
| `OCI_REGION` | `ap-batam-1` (boleh dikosongkan, default-nya sudah Batam) | Tidak |
| `OCI_COMPARTMENT_OCID` | OCID compartment. Kosongkan untuk memakai root compartment (sama dengan tenancy). Ada di ☰ > **Identity & Security** > **Compartments** | Tidak |
| `OCI_IMAGE_OCID` | OCID image tertentu. Kosongkan supaya skrip otomatis memilih Ubuntu 24.04 terbaru untuk ARM | Tidak |
| `OCI_KEY_PASSPHRASE` | hanya kalau private key-mu memakai passphrase | Tidak |

Pengaturan opsional (bukan rahasia) bisa diisi di tab **Variables** pada halaman yang sama: `OCPUS` (default 2), `MEMORY_GB` (default 12), `BOOT_VOLUME_GB` (default 50), `INSTANCE_NAME` (default `batam-free`), `UBUNTU_VERSION` (default `24.04`).

## Langkah 5: Jalankan

1. Buka tab **Actions** di repo ini.
2. Pilih workflow **Ambil Oracle Free (Batam)** di kiri.
3. Klik **Run workflow** > **Run workflow** untuk mencoba sekarang.

Setelah itu workflow jalan sendiri tiap 30 menit. Di setiap run, buka ringkasannya untuk melihat hasilnya:

- **Secret Oracle belum diisi**: run hijau tapi belum mencoba apa pun. Isi secret di Langkah 4.
- **Kapasitas belum tersedia**: normal, akan dicoba lagi otomatis.
- **Run berwarna merah**: ada masalah selain kapasitas (biasanya secret salah). Baca pesan error-nya, perbaiki secret, lalu jalankan ulang.
- **Berhasil**: muncul issue baru berisi IP server, dan workflow mati sendiri. Login dengan `ssh -i ~/.ssh/oracle_batam ubuntu@<IP>`.

Kalau di compartment sudah ada instance A1 yang hidup, skrip tidak akan membuat yang baru dan langsung mematikan workflow.

## Catatan GitHub Actions

Repo ini dibuat publik karena GitHub tidak menjalankan jadwal (cron) di repo privat pada akun gratis. Secret tetap tersembunyi, tapi kode, log run, dan issue hasilnya bisa dilihat siapa pun. Di repo publik, menit Actions tidak dibatasi.

GitHub mematikan jadwal di repo publik yang tidak ada commit selama 60 hari. Kalau sampai selama itu server belum didapat, buat commit kecil apa saja supaya jadwalnya tetap hidup.

Untuk mengaktifkan lagi workflow setelah mati: tab **Actions** > pilih workflow > **Enable workflow**.
