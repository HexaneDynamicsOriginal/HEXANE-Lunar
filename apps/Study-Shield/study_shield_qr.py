import qrcode

def generate_matrix(text):
    qr=qrcode.QRCode(border=0)
    qr.add_data(text)
    qr.make(fit=True)
    return qr.get_matrix()
