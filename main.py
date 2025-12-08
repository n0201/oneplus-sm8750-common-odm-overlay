import argparse
import os
import sys
import subprocess
import shutil
import tempfile
import zipfile


def convert_if_sparse(path):
    """Detects sparse images and converts them to raw."""
    with open(path, "rb") as f:
        magic = f.read(4)

    # Android sparse magic = 0x3AFF26ED (little endian)
    if magic == b'\x3A\xFF\x26\xED':
        raw_path = path + "_raw.img"
        print(f"[+] Converting sparse → raw: {path}")
        subprocess.run(["simg2img", path, raw_path], check=True)
        return raw_path

    return path


def mount_and_copy_odm(odm_img_path, dest_dir):
    """Mount odm.img temporarily and copy specific firmware files to destination directory."""
    print(f"[+] Processing ODM image: {odm_img_path}")
    
    # Files and folders to copy from firmware directory
    firmware_items = [
        "uff_face.b00",
        "uff_face.b01",
        "uff_face.b02",
        "uff_face.b03",
        "uff_face.b04",
        "uff_face.b05",
        "uff_face.b06",
        "uff_face.b07",
        "uff_face.b08",
        "uff_face.mdt",
        "uff_qcom.b00",
        "uff_qcom.b01",
        "uff_qcom.b02",
        "uff_qcom.b03",
        "uff_qcom.b04",
        "uff_qcom.b05",
        "uff_qcom.b06",
        "uff_qcom.b07",
        "uff_qcom.b08",
        "uff_qcom.mdt",
    ]
    
    # Files and folders to copy from fastchg subdirectory
    fastchg_items = [
        "charging_thermal_config_default.txt",
        "silicon_p_x23_bms_heating_config.txt",
        "silicon_p_x23_charge_time_config.csv",
        "silicon_p_x23_charging_thermal_config_default.txt",
    ]
    
    # Files to copy from fastchg/24600 subdirectory
    fastchg_24600_items = [
        "charging_hyper_mode_config.txt",
        "silicon_p_x23_charging_hyper_mode_config.txt",
    ]
    
    # Create a temporary mount point
    with tempfile.TemporaryDirectory() as mount_point:
        print(f"[+] Mounting {odm_img_path} to {mount_point}")
        
        # Mount the image
        try:
            subprocess.run(
                ["sudo", "mount", "-o", "ro", odm_img_path, mount_point],
                check=True
            )
        except subprocess.CalledProcessError as e:
            print(f"[!] Failed to mount ODM image: {e}")
            sys.exit(1)
        
        try:
            # Copy only specific firmware files
            firmware_src_dir = os.path.join(mount_point, "firmware")
            firmware_dst_dir = os.path.join(dest_dir, "firmware")
            
            if os.path.exists(firmware_src_dir):
                os.makedirs(firmware_dst_dir, exist_ok=True)
                print(f"[+] Copying specific firmware files from {firmware_src_dir}")
                
                # Copy firmware files
                for item in firmware_items:
                    src = os.path.join(firmware_src_dir, item)
                    dst = os.path.join(firmware_dst_dir, item)
                    
                    if os.path.exists(src):
                        shutil.copy2(src, dst)
                        print(f"  [+] Copied file: {item}")
                    else:
                        print(f"  [!] File not found: {item}")
                
                # Copy fastchg folder with selective files
                fastchg_src_dir = os.path.join(firmware_src_dir, "fastchg")
                fastchg_dst_dir = os.path.join(firmware_dst_dir, "fastchg")
                
                if os.path.exists(fastchg_src_dir):
                    os.makedirs(fastchg_dst_dir, exist_ok=True)
                    print(f"[+] Copying specific fastchg files from {fastchg_src_dir}")
                    
                    for item in fastchg_items:
                        src = os.path.join(fastchg_src_dir, item)
                        dst = os.path.join(fastchg_dst_dir, item)
                        
                        if os.path.exists(src):
                            if os.path.isdir(src):
                                # Copy 24600 directory with selective files
                                os.makedirs(dst, exist_ok=True)
                                print(f"  [+] Copying specific files from fastchg/{item}/")
                                
                                for sub_item in fastchg_24600_items:
                                    sub_src = os.path.join(src, sub_item)
                                    sub_dst = os.path.join(dst, sub_item)
                                    
                                    if os.path.exists(sub_src):
                                        shutil.copy2(sub_src, sub_dst)
                                        print(f"    [+] Copied file: fastchg/{item}/{sub_item}")
                                    else:
                                        print(f"    [!] File not found: fastchg/{item}/{sub_item}")
                            else:
                                # Copy file
                                shutil.copy2(src, dst)
                                print(f"  [+] Copied file: fastchg/{item}")
                        else:
                            print(f"  [!] Item not found: fastchg/{item}")
                else:
                    print(f"[!] fastchg directory not found in firmware")
                
                print(f"[+] Firmware files copied successfully!")
            else:
                print(f"[!] Firmware directory not found in mounted image")
        finally:
            # Unmount the image
            print(f"[+] Unmounting {mount_point}")
            try:
                subprocess.run(["sudo", "umount", mount_point], check=True)
            except subprocess.CalledProcessError as e:
                print(f"[!] Warning: Failed to unmount: {e}")


def copy_nvbk(nvbk_img_path, dest_dir):
    """Copy nvbk.img (oplusstanvbk.img) directly to destination directory."""
    print(f"[+] Copying NVBK image: {nvbk_img_path}")
    
    dest_file = os.path.join(dest_dir, "oplusstanvbk.img")
    shutil.copy2(nvbk_img_path, dest_file)
    print(f"[+] NVBK copied to: {dest_file}")


def build_magisk_zip(script_dir):
    """Create a flashable Magisk module ZIP from the current directory."""
    zip_path = os.path.join(script_dir, "magisk_module.zip")
    script_path = os.path.join(script_dir, "main.py")
    update_json_path = os.path.join(script_dir, "update.json")
    git_dir = os.path.join(script_dir, ".git")
    
    print(f"\n[+] Creating flashable Magisk module: {zip_path}")
    
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(script_dir):
            # Skip .git directory
            dirs[:] = [d for d in dirs if d != ".git"]
            
            for file in files:
                file_path = os.path.join(root, file)
                
                # Skip main.py, update.json, and the zip file itself
                if file_path == script_path or file_path == update_json_path or file_path == zip_path:
                    continue
                
                # Calculate archive name (relative path from script_dir)
                arcname = os.path.relpath(file_path, script_dir)
                zf.write(file_path, arcname)
                print(f"  [+] Added: {arcname}")
    
    print(f"[+] Magisk module ZIP created: {zip_path}")


def main():
    parser = argparse.ArgumentParser(description="ODM and NVBK module builder")
    parser.add_argument("--odm", type=str, required=True, help="Path to odm.img")
    parser.add_argument("--nvbk", type=str, required=True, help="Path to nvbk.img")
    args = parser.parse_args()

    # Verify existence
    for p in [args.odm, args.nvbk]:
        if not os.path.isfile(p):
            print(f"[!] File {p} does not exist.")
            sys.exit(1)

    # Get the script directory to determine output directories
    script_dir = os.path.dirname(os.path.abspath(__file__))
    odm_dir = os.path.join(script_dir, "odm")
    nvbk_dir = os.path.join(script_dir, "nvbk")

    # Create output directories
    os.makedirs(odm_dir, exist_ok=True)
    os.makedirs(nvbk_dir, exist_ok=True)

    # Convert sparse → raw if needed
    odm_raw = convert_if_sparse(args.odm)
    nvbk_raw = convert_if_sparse(args.nvbk)

    # Process ODM image (mount and copy)
    mount_and_copy_odm(odm_raw, odm_dir)

    # Copy NVBK image directly
    copy_nvbk(nvbk_raw, nvbk_dir)

    print("[+] Processing complete!")
    
    # Create flashable Magisk module ZIP
    build_magisk_zip(script_dir)


if __name__ == "__main__":
    main()