# Oracle Free Batam

Skrip GitHub Actions yang terus mencoba membuat server **Always Free Ampere A1** (`VM.Standard.A1.Flex`) di Oracle Cloud region Batam (`ap-batam-1`) sampai kapasitasnya tersedia.

Begitu berhasil, workflow membuat issue berisi IP servernya lalu mematikan dirinya sendiri, jadi tidak akan membuat server kedua. Kalau di akunmu sudah ada server A1 yang hidup, skrip juga tidak membuat yang baru.

Kamu tidak perlu mengubah kode sama sekali. Cukup salin repo ini, isi secret, lalu pasang pemicu di cron-job.org.

## Daftar isi

1. [Sebelum mulai](#sebelum-mulai)
2. [Salin repo ini](#langkah-1-salin-repo-ini)
3. [Buat API key Oracle](#langkah-2-buat-api-key-oracle)
4. [Siapkan jaringan (VCN)](#langkah-3-siapkan-jaringan-vcn)
5. [Buat SSH key](#langkah-4-buat-ssh-key)
6. [Isi secret di GitHub](#langkah-5-isi-secret-di-github)
7. [Coba jalankan manual](#langkah-6-coba-jalankan-manual)
8. [Pasang pemicu di cron-job.org](#langkah-7-pasang-pemicu-di-cron-joborg)
9. [Setelah server didapat](#setelah-server-didapat)
10. [Tips dan masalah umum](#tips-dan-masalah-umum)

## Sebelum mulai

- **Home region harus Batam.** Server Always Free hanya bisa dibuat di home region akun Oracle-mu. Cek di Oracle Cloud Console, menu region di pojok kanan atas: region bertanda *Home* harus **Indonesia North (Batam)**. Home region tidak bisa diganti. Kalau home region-mu lain, isi secret `OCI_REGION` dengan identifier region itu (misalnya `ap-singapore-1`).
- **Ukuran default 2 OCPU / 12 GB RAM / boot 50 GB.** Itu batas Always Free A1 untuk akun Free Tier menurut [dokumentasi Oracle](https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm). Lihat [tips soal PAYG](#tips-dan-masalah-umum) kalau mau 4 OCPU / 24 GB.
- **Kenapa butuh cron-job.org?** Jadwal bawaan GitHub (`schedule`) sering telat berjam-jam atau tidak jalan sama sekali, terutama di repo baru. Jadi workflow ini dipicu dari cron-job.org tiap 30 menit.

## Langkah 1: Salin repo ini

Klik tombol **Use this template** > **Create a new repository** di halaman repo ini, lalu beri nama bebas, misalnya `oracle-free-batam`. Kalau tombol itu tidak ada, klik **Fork** saja. Di repo hasil fork, buka tab **Actions** dan klik tombol untuk mengizinkan workflow berjalan.

Pilih **Public** supaya menit GitHub Actions tidak dibatasi. Secret Oracle tetap tersembunyi walau repo publik, tapi log run dan issue hasilnya (termasuk IP server) bisa dilihat orang. Kalau memilih Private, akun GitHub gratis hanya dapat 2.000 menit Actions per bulan, cukup untuk sekitar 1 run tiap 30 menit.

## Langkah 2: Buat API key Oracle

1. Login ke Oracle Cloud Console.
2. Klik ikon profil (kanan atas) > **My profile**.
3. Di bagian **Resources**, pilih **API keys** > **Add API key**.
4. Pilih **Generate API key pair**, lalu klik **Download private key** (file `.pem`). Simpan baik-baik dan jangan dibagikan.
5. Klik **Add**. Oracle menampilkan *Configuration file preview* berisi `user`, `fingerprint`, `tenancy`, dan `region`. Salin nilai-nilai itu untuk Langkah 5.

## Langkah 3: Siapkan jaringan (VCN)

1. Menu ☰ > **Networking** > **Virtual cloud networks**.
2. Klik **Start VCN Wizard** > **Create VCN with Internet Connectivity**.
3. Isi **VCN name** (misalnya `vcn-batam`). Bagian lain biarkan bawaannya. Klik **Next** > **Create**.
4. Buka VCN tadi > **Subnets** > pilih yang namanya berawalan **public subnet** > salin **OCID**-nya. Jangan pakai subnet privat, karena server tidak akan dapat IP publik.

## Langkah 4: Buat SSH key

Di laptop:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/oracle_batam
```

Isi file `~/.ssh/oracle_batam.pub` (satu baris, diawali `ssh-ed25519`) dipakai untuk secret `OCI_SSH_PUBLIC_KEY`. File tanpa `.pub` adalah kunci privat untuk login nanti, jangan diunggah ke mana pun.

## Langkah 5: Isi secret di GitHub

Di repo hasil salinanmu: **Settings** > **Secrets and variables** > **Actions** > **New repository secret**.

| Nama secret | Isi | Wajib? |
|---|---|---|
| `OCI_USER_OCID` | nilai `user` dari Langkah 2 (diawali `ocid1.user.`) | Ya |
| `OCI_TENANCY_OCID` | nilai `tenancy` dari Langkah 2 (diawali `ocid1.tenancy.`) | Ya |
| `OCI_FINGERPRINT` | nilai `fingerprint` dari Langkah 2 | Ya |
| `OCI_PRIVATE_KEY` | seluruh isi file `.pem`, termasuk baris `-----BEGIN PRIVATE KEY-----` dan `-----END PRIVATE KEY-----` | Ya |
| `OCI_SUBNET_OCID` | OCID public subnet dari Langkah 3 | Ya |
| `OCI_SSH_PUBLIC_KEY` | isi file `.pub` dari Langkah 4 | Ya |
| `OCI_REGION` | kosongkan untuk Batam (`ap-batam-1`), atau isi home region-mu | Tidak |
| `OCI_COMPARTMENT_OCID` | kosongkan untuk root compartment | Tidak |
| `OCI_IMAGE_OCID` | kosongkan supaya otomatis memakai Ubuntu 24.04 ARM terbaru | Tidak |
| `OCI_KEY_PASSPHRASE` | hanya kalau private key-mu memakai passphrase | Tidak |

Pengaturan opsional (bukan rahasia) ada di tab **Variables** pada halaman yang sama:

| Nama variable | Default |
|---|---|
| `OCPUS` | `2` |
| `MEMORY_GB` | `12` |
| `BOOT_VOLUME_GB` | `50` |
| `INSTANCE_NAME` | `batam-free` |
| `UBUNTU_VERSION` | `24.04` |

## Langkah 6: Coba jalankan manual

1. Buka tab **Actions**. Kalau GitHub meminta, klik tombol untuk mengaktifkan workflow.
2. Pilih **Ambil Oracle Free (Batam)** di kiri > **Run workflow** > **Run workflow**.
3. Buka run-nya dan baca ringkasannya:
   - **Kapasitas belum tersedia** atau `Out of host capacity`: normal. Artinya secret sudah benar, tinggal menunggu.
   - **Run merah:** ada masalah lain, biasanya secret salah. Baca pesan error-nya, perbaiki secret, lalu jalankan ulang.
   - **Berhasil:** lanjut ke [Setelah server didapat](#setelah-server-didapat).

## Langkah 7: Pasang pemicu di cron-job.org

### 7a. Buat token GitHub

1. Di GitHub, klik foto profil > **Settings** > gulir ke bawah > **Developer settings** > **Personal access tokens** > **Fine-grained tokens** > **Generate new token**. Developer settings ada di Settings akun, bukan Settings repo.
2. **Token name:** bebas, misalnya `cronjob`.
3. **Expiration:** 90 hari.
4. **Repository access:** **Only select repositories**, pilih repo hasil salinanmu saja.
5. **Permissions:** tambahkan **Actions** dan setel ke **Read and write**. Yang lain biarkan.
6. Klik **Generate token** dan langsung salin. GitHub hanya menampilkannya sekali. Jangan bagikan token ini ke siapa pun, termasuk ke chat atau screenshot.

### 7b. Buat cron job

Daftar gratis di cron-job.org, lalu klik **Create cronjob**.

Tab **Common**:

- **Title:** bebas, misalnya `hunting vps`.
- **URL:** ganti `USERNAME` dan `NAMA-REPO` dengan milikmu:
  ```
  https://api.github.com/repos/USERNAME/NAMA-REPO/actions/workflows/launch.yml/dispatches
  ```
- **Execution schedule:** **Every 30 minutes**.

Tab **Advanced**:

- **Requires HTTP authentication:** biarkan mati.
- **Headers:** tambahkan 3 header ini:

  | Key | Value |
  |---|---|
  | `Authorization` | `Bearer TOKEN_KAMU` |
  | `Accept` | `application/vnd.github+json` |
  | `Content-Type` | `application/json` |

- **Request method:** **POST**.
- **Request body:**
  ```json
  {"ref":"main"}
  ```

Klik **Save**, lalu **Test run**. Hasil yang benar adalah **204 No Content**, dan di tab Actions muncul run baru.

| Hasil Test run | Artinya |
|---|---|
| `204 No Content` | Berhasil |
| `401 Unauthorized` | Token salah atau tidak diterima. Pastikan isinya `Bearer ` (dengan satu spasi) lalu token lengkap yang diawali `github_pat_` |
| `403 Forbidden` | Izin token kurang. Pastikan **Actions** disetel **Read and write** dan repo yang benar dipilih |
| `404 Not Found` | URL salah. Cek username, nama repo, dan nama file `launch.yml` |
| `422` | Body salah, branch bukan `main`, atau workflow sedang dimatikan. Cek isi `{"ref":"main"}` dan status workflow di tab Actions |

## Setelah server didapat

Workflow mati sendiri dan muncul issue berisi IP server. Lalu:

1. Login: `ssh -i ~/.ssh/oracle_batam ubuntu@IP_SERVER`
2. Hapus cron job di cron-job.org, dan hapus token GitHub-nya karena sudah tidak dipakai.
3. Update sistem dan atur zona waktu:
   ```bash
   sudo apt update && sudo apt upgrade -y
   sudo timedatectl set-timezone Asia/Jakarta
   ```
4. Hanya port 22 (SSH) yang terbuka secara bawaan. Untuk port lain (misalnya 80 atau 443), buka di **dua tempat**: Security List subnet di Console, dan firewall `iptables` di dalam server.

Untuk menyalakan workflow lagi: tab **Actions** > pilih workflow > **Enable workflow**.

## Tips dan masalah umum

- **Berminggu-minggu masih `Out of host capacity`.** Batam termasuk region yang ramai. Banyak orang melaporkan server A1 lebih cepat didapat setelah akun di-upgrade ke **Pay As You Go** (Billing > Upgrade and Manage Payment). Upgrade menahan sementara sekitar $100 di kartu untuk verifikasi, lalu dikembalikan. Resource Always Free tetap gratis, tapi pemakaian di atas jatah gratis akan ditagih. Itu keputusanmu sendiri.
- **Pasang budget alert.** Setelah PAYG, buat budget di Billing > Budgets dengan alert **Actual Spend**, **Absolute Amount**, **0.01**, supaya ada email kalau muncul tagihan sekecil apa pun.
- **Mau 4 OCPU / 24 GB?** Sebagian akun PAYG mendapat jatah 3.000 OCPU-jam / 18.000 GB-jam. Cek banner kuning di Compute > Instances. Kalau tertulis 3.000 / 18.000, isi variable `OCPUS` = `4` dan `MEMORY_GB` = `24`. Kalau tertulis 1.500 / 9.000, tetap 2 / 12, karena kelebihannya akan ditagih.
