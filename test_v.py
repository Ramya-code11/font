import vtracer
import traceback

try:
    vtracer.convert_image_to_svg_py(
        "extracted_images/unib95.png",
        "test_vtracer.svg"
    )
    with open("test_vtracer.svg", "r") as f:
        print(f.read()[:500])
except Exception as e:
    traceback.print_exc()
