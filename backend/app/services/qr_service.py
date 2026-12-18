import io

import qrcode
import qrcode.image.svg


def generate_qr_bytes(url: str, fmt: str = "png") -> tuple[bytes, str]:
    """Generate a QR code image as PNG or SVG bytes along with its MIME type."""
    fmt_lower = fmt.lower()
    if fmt_lower == "svg":
        factory = qrcode.image.svg.SvgPathImage
        img = qrcode.make(url, image_factory=factory, box_size=12, border=2)
        buf = io.BytesIO()
        img.save(buf)
        return buf.getvalue(), "image/svg+xml"

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="#ffffff")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue(), "image/png"
