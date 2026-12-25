"""Coba buat instance Always Free Ampere A1 di Oracle Cloud (default: Batam, ap-batam-1).

Dijalankan oleh GitHub Actions. Semua kredensial dibaca dari environment
(diisi dari GitHub Secrets), tidak ada yang disimpan di repo.

Hasil ditulis ke GITHUB_OUTPUT sebagai `result`:
  created  -> instance berhasil dibuat
  exists   -> sudah ada instance A1 di compartment, tidak membuat yang baru
  retry    -> kapasitas belum ada / dibatasi sementara, coba lagi nanti
Error lain (misalnya secret salah) membuat skrip keluar dengan kode 1.
"""

import os
import sys
import time

import oci

SHAPE = "VM.Standard.A1.Flex"


def env(name, default=None, required=True):
    value = os.environ.get(name, "").strip()
    if value:
        return value
    if default is not None:
        return default
    if required:
        sys.exit(f"::error::Secret/variabel {name} belum diisi.")
    return None


def set_output(key, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a") as f:
            f.write(f"{key}={value}\n")


def summary(text):
    print(text)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a") as f:
            f.write(text + "\n")


def is_retryable(err: oci.exceptions.ServiceError) -> bool:
    msg = (err.message or "").lower()
    if "capacity" in msg:  # "Out of host capacity", "Out of capacity for shape ..."
        return True
    if err.status == 429 or err.code == "TooManyRequests":
        return True
    if err.status in (500, 502, 503, 504):
        return True
    return False


def find_existing(compute, compartment):
    instances = oci.pagination.list_call_get_all_results(
        compute.list_instances, compartment_id=compartment
    ).data
    alive = [
        i
        for i in instances
        if i.shape == SHAPE and i.lifecycle_state not in ("TERMINATED", "TERMINATING")
    ]
    return alive[0] if alive else None


def pick_image(compute, compartment):
    image = env("OCI_IMAGE_OCID", required=False)
    if image:
        return image
    os_version = env("UBUNTU_VERSION", default="24.04")
    images = compute.list_images(
        compartment_id=compartment,
        operating_system="Canonical Ubuntu",
        operating_system_version=os_version,
        shape=SHAPE,
        sort_by="TIMECREATED",
        sort_order="DESC",
    ).data
    if not images:
        sys.exit(
            f"::error::Tidak menemukan image Ubuntu {os_version} untuk {SHAPE}. "
            "Isi secret OCI_IMAGE_OCID secara manual."
        )
    print(f"Memakai image: {images[0].display_name}")
    return images[0].id


def public_ip(compute, network, compartment, instance_id):
    attachments = compute.list_vnic_attachments(
        compartment_id=compartment, instance_id=instance_id
    ).data
    for att in attachments:
        if att.vnic_id:
            vnic = network.get_vnic(att.vnic_id).data
            if vnic.public_ip:
                return vnic.public_ip
    return None


def write_result(lines):
    with open("result.md", "w") as f:
        f.write("\n".join(lines) + "\n")
    for line in lines:
        summary(line)


REQUIRED = (
    "OCI_USER_OCID",
    "OCI_TENANCY_OCID",
    "OCI_FINGERPRINT",
    "OCI_PRIVATE_KEY",
    "OCI_SUBNET_OCID",
    "OCI_SSH_PUBLIC_KEY",
)


def main():
    if not any(os.environ.get(n, "").strip() for n in REQUIRED):
        summary("Secret Oracle belum diisi, jadi belum ada yang dicoba. Lihat README.")
        set_output("result", "unconfigured")
        return

    config = {
        "user": env("OCI_USER_OCID"),
        "tenancy": env("OCI_TENANCY_OCID"),
        "fingerprint": env("OCI_FINGERPRINT"),
        "key_content": env("OCI_PRIVATE_KEY"),
        "region": env("OCI_REGION", default="ap-batam-1"),
    }
    passphrase = env("OCI_KEY_PASSPHRASE", required=False)
    if passphrase:
        config["pass_phrase"] = passphrase
    oci.config.validate_config(config)

    compartment = env("OCI_COMPARTMENT_OCID", default=config["tenancy"])
    subnet = env("OCI_SUBNET_OCID")
    ssh_key = env("OCI_SSH_PUBLIC_KEY")
    name = env("INSTANCE_NAME", default="batam-free")
    ocpus = float(env("OCPUS", default="2"))
    memory = float(env("MEMORY_GB", default="12"))
    boot_gb = int(env("BOOT_VOLUME_GB", default="50"))

    compute = oci.core.ComputeClient(config)
    network = oci.core.VirtualNetworkClient(config)
    identity = oci.identity.IdentityClient(config)

    existing = find_existing(compute, compartment)
    if existing:
        write_result(
            [
                "## Instance A1 sudah ada",
                f"- Nama: `{existing.display_name}`",
                f"- Status: `{existing.lifecycle_state}`",
                f"- Region: `{config['region']}`",
                "",
                "Tidak membuat instance baru. Workflow akan dimatikan.",
            ]
        )
        set_output("result", "exists")
        return

    image = pick_image(compute, compartment)
    ads = identity.list_availability_domains(compartment_id=config["tenancy"]).data

    for ad in ads:
        details = oci.core.models.LaunchInstanceDetails(
            availability_domain=ad.name,
            compartment_id=compartment,
            display_name=name,
            shape=SHAPE,
            shape_config=oci.core.models.LaunchInstanceShapeConfigDetails(
                ocpus=ocpus, memory_in_gbs=memory
            ),
            source_details=oci.core.models.InstanceSourceViaImageDetails(
                image_id=image, boot_volume_size_in_gbs=boot_gb
            ),
            create_vnic_details=oci.core.models.CreateVnicDetails(
                subnet_id=subnet, assign_public_ip=True
            ),
            metadata={"ssh_authorized_keys": ssh_key},
        )
        print(f"Mencoba {SHAPE} {ocpus:g} OCPU / {memory:g} GB di {ad.name} ...")
        try:
            instance = compute.launch_instance(details).data
        except oci.exceptions.ServiceError as err:
            if is_retryable(err):
                print(f"  Belum bisa ({err.status} {err.code}): {err.message}")
                continue
            sys.exit(f"::error::Gagal ({err.status} {err.code}): {err.message}")

        # Berhasil. Tunggu sampai RUNNING (maks ~5 menit) untuk dapat IP publik.
        ip = None
        for _ in range(30):
            state = compute.get_instance(instance.id).data.lifecycle_state
            if state == "RUNNING":
                ip = public_ip(compute, network, compartment, instance.id)
                break
            time.sleep(10)
        write_result(
            [
                "## Berhasil! Instance Always Free sudah dibuat",
                f"- Nama: `{name}`",
                f"- Shape: `{SHAPE}` ({ocpus:g} OCPU, {memory:g} GB RAM, boot {boot_gb} GB)",
                f"- Region / AD: `{config['region']}` / `{ad.name}`",
                f"- IP publik: `{ip or 'belum muncul, cek di Console'}`",
                "",
                f"SSH: `ssh ubuntu@{ip or '<IP>'}`",
                "",
                "Workflow akan dimatikan supaya tidak membuat instance kedua.",
            ]
        )
        set_output("result", "created")
        return

    summary("Kapasitas belum tersedia. Akan dicoba lagi di jadwal berikutnya.")
    set_output("result", "retry")


if __name__ == "__main__":
    main()
