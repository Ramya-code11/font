import server
import traceback
import sys

with open("test_log.txt", "w") as f:
    try:
        f.write("Starting...\n")
        f.flush()
        positions = server.create_template_image('template_hidden.png', server.tamil_chars)
        f.write("Created template...\n")
        f.flush()
        server.extract_and_vectorize('temp_upload.png', positions)
        f.write("Extracted and vectorized...\n")
        f.flush()
        server.build_font()
        f.write("Built font...\n")
        f.flush()
        import shutil
        shutil.copy('output_font/TamilHandwritten.ttf', 'frontend/public/TamilHandWritten.ttf')
        f.write('Regenerated with vtracer successfully!\n')
    except Exception as e:
        traceback.print_exc(file=f)
