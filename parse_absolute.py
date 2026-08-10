import pymupdf
import html

# We will generate <p> tags with absolute positioning based on the bounding boxes.
# Wait, let's look at the example URL given by the user:
# The user said:
# "Pastikan juga layout paragraf harus padat dengan pendekatan absolute resolution seperti contoh pada gambar dan referensi file: https://github.com/wilsonoey/tes-convert-pdf-ke-moodle-xml/blob/main/contoh_layout_paragraf_yang_padat.xml"
# But the file `contoh_layout_paragraf_yang_padat.xml` is exactly the same file as I have locally, which has standard <p> tags!
