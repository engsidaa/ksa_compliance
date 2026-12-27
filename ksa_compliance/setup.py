from ksa_compliance.patches._2026_03_16_add_zatca_images import execute as add_images


def after_install():
    print('Starting post-installation setup...')
    print("Adding Add images from the app's public folder to File Documents...")
    add_images()
    print('Post-installation setup complete.')
