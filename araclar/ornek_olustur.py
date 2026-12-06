"""Hayali 'Ornek Gida Dagitim' icin urunler.xlsx ve bayiler.xlsx uretir (ornek/ klasorune).
Markalar ve kisiler uydurmadir. Telefonlar 0555 000 00 xx araliginda, gercek kisilere ait degildir."""
from pathlib import Path

import openpyxl

KLASOR = Path(__file__).resolve().parent.parent / "ornek"

URUNLER = [
    # Kod, Ürün Adı, Marka, Kategori, Birim, Koli İçi, Fiyat, Stok, Diğer Adlar
    ("YAG-001", "Ayçiçek Yağı 5 L", "Altınbaşak", "Yağ", "koli", 4, 1240, 180, "sıvı yağ beşlik, beş litrelik yağ, teneke yağ"),
    ("YAG-002", "Ayçiçek Yağı 1 L", "Altınbaşak", "Yağ", "koli", 12, 690, 220, "litrelik yağ, birlik yağ"),
    ("YAG-003", "Zeytinyağı Riviera 1 L", "Ege Dalı", "Yağ", "koli", 12, 2950, 60, "zeytin yağı, riviera"),
    ("YAG-004", "Sızma Zeytinyağı 5 L", "Ege Dalı", "Yağ", "koli", 4, 5800, 0, "sızma yağ beşlik"),
    ("SKR-001", "Toz Şeker 5 kg", "Tatlıova", "Şeker", "koli", 4, 760, 150, "beş kiloluk şeker, toz şeker beşlik"),
    ("SKR-002", "Toz Şeker 50 kg Çuval", "Tatlıova", "Şeker", "çuval", None, 1850, 40, "çuval şeker, elli kilo şeker"),
    ("SKR-003", "Küp Şeker 1 kg", "Tatlıova", "Şeker", "koli", 12, 820, 90, "kesme şeker, kutu şeker"),
    ("UN-001", "Buğday Unu 5 kg", "Değirmentaşı", "Un", "koli", 4, 420, 200, "beşlik un, ekmeklik un"),
    ("UN-002", "Buğday Unu 25 kg Çuval", "Değirmentaşı", "Un", "çuval", None, 520, 75, "çuval un, yirmi beş kilo un"),
    ("BKL-001", "Pilavlık Pirinç 1 kg", "Karacabey Tarla", "Bakliyat", "koli", 10, 690, 130, "baldo pirinç, pirinç"),
    ("BKL-002", "Bulgur Pilavlık 1 kg", "Karacabey Tarla", "Bakliyat", "koli", 10, 380, 160, "pilavlık bulgur, iri bulgur"),
    ("BKL-003", "Kırmızı Mercimek 1 kg", "Karacabey Tarla", "Bakliyat", "koli", 10, 520, 110, "mercimek"),
    ("BKL-004", "Kuru Fasulye 1 kg", "Karacabey Tarla", "Bakliyat", "koli", 10, 780, 85, "fasulye, dermason"),
    ("BKL-005", "Nohut 1 kg", "Karacabey Tarla", "Bakliyat", "koli", 10, 610, 95, "koçbaşı nohut"),
    ("MKR-001", "Spagetti Makarna 500 g", "Lezzetli", "Makarna", "koli", 20, 410, 300, "spagetti, uzun makarna"),
    ("MKR-002", "Burgu Makarna 500 g", "Lezzetli", "Makarna", "koli", 20, 410, 280, "burgu"),
    ("MKR-003", "Arpa Şehriye 500 g", "Lezzetli", "Makarna", "koli", 20, 400, 140, "şehriye, arpa şehriye"),
    ("SLC-001", "Domates Salçası 830 g", "Bahçe Sofrası", "Konserve", "koli", 12, 980, 120, "salça, domates salçası teneke, kavanoz salça"),
    ("SLC-002", "Biber Salçası 650 g", "Bahçe Sofrası", "Konserve", "koli", 12, 1150, 70, "acı biber salçası"),
    ("KNS-001", "Ton Balığı 3x80 g", "Mavi Koy", "Konserve", "koli", 16, 1980, 50, "ton balığı üçlü"),
    ("CAY-001", "Siyah Çay 1 kg", "Rize Yamaç", "Çay", "koli", 12, 3600, 90, "dökme çay, kiloluk çay"),
    ("CAY-002", "Demlik Poşet Çay 100'lü", "Rize Yamaç", "Çay", "koli", 12, 2150, 70, "poşet çay, demlik çay"),
    ("KHV-001", "Türk Kahvesi 100 g", "Kervansaray", "Kahve", "koli", 24, 1920, 65, "kahve, türk kahvesi"),
    ("SUT-001", "Uzun Ömürlü Süt 1 L", "Yayla Sütü", "Süt", "koli", 12, 470, 250, "kutu süt, litrelik süt"),
    ("SUT-002", "Ayran 200 ml", "Yayla Sütü", "Süt", "koli", 24, 310, 400, "küçük ayran, bardak ayran"),
    ("SUT-003", "Ayran 1 L", "Yayla Sütü", "Süt", "koli", 12, 430, 150, "litrelik ayran, büyük ayran"),
    ("PYN-001", "Beyaz Peynir 1 kg", "Yayla Sütü", "Peynir", "koli", 6, 1790, 45, "tam yağlı beyaz peynir, kiloluk peynir"),
    ("PYN-002", "Kaşar Peyniri 600 g", "Yayla Sütü", "Peynir", "koli", 8, 2450, 0, "kaşar"),
    ("YMR-001", "Yumurta 30'lu L", "Köy Kümesi", "Yumurta", "koli", 12, 1520, 80, "viyol yumurta, otuzlu yumurta"),
    ("ICE-001", "Kola 1 L", "Serinlik", "İçecek", "koli", 12, 480, 300, "kola litrelik, cola"),
    ("ICE-002", "Kola 330 ml Kutu", "Serinlik", "İçecek", "koli", 24, 760, 260, "kutu kola"),
    ("ICE-003", "Gazoz 1 L", "Serinlik", "İçecek", "koli", 12, 420, 180, "gazoz, sade gazoz"),
    ("ICE-004", "Meyve Suyu Şeftali 1 L", "Bahçe Sofrası", "İçecek", "koli", 12, 610, 140, "şeftali suyu, meyve suyu"),
    ("ICE-005", "Meyve Suyu Vişne 1 L", "Bahçe Sofrası", "İçecek", "koli", 12, 610, 120, "vişne suyu"),
    ("ICE-006", "Maden Suyu 200 ml", "Kaynak Taşı", "İçecek", "koli", 24, 290, 500, "soda, maden suyu"),
    ("ICE-007", "Soğuk Çay Limon 330 ml", "Serinlik", "İçecek", "koli", 24, 720, 0, "ice tea, soğuk çay"),
    ("SU-001", "Pet Su 0,5 L", "Kaynak Taşı", "Su", "koli", 24, 165, 900, "küçük su, yarımlık su"),
    ("SU-002", "Pet Su 1,5 L", "Kaynak Taşı", "Su", "koli", 6, 95, 700, "bir buçukluk su, büyük su"),
    ("SU-003", "Damacana Su 19 L", "Kaynak Taşı", "Su", "adet", None, 120, 140, "damacana, büyük bidon su"),
    ("ATS-001", "Çikolatalı Gofret 36 g", "Neşeli", "Atıştırmalık", "koli", 24, 380, 350, "gofret"),
    ("ATS-002", "Kakaolu Bisküvi 100 g", "Neşeli", "Atıştırmalık", "koli", 24, 420, 300, "bisküvi"),
    ("ATS-003", "Patates Cipsi 105 g", "Çıtır", "Atıştırmalık", "koli", 18, 610, 210, "cips, patates cipsi"),
    ("ATS-004", "Tuzlu Kraker 60 g", "Çıtır", "Atıştırmalık", "koli", 24, 340, 190, "kraker"),
    ("ATS-005", "Sade Lokum 500 g", "Saray Tatlısı", "Atıştırmalık", "koli", 12, 1300, 40, "lokum"),
    ("TMZ-001", "Bulaşık Deterjanı 750 ml", "Parıltı", "Temizlik", "koli", 12, 540, 160, "bulaşık sabunu, sıvı bulaşık"),
    ("TMZ-002", "Çamaşır Suyu 4 L", "Parıltı", "Temizlik", "koli", 4, 360, 140, "çamaşır suyu, klor"),
    ("TMZ-003", "Tuvalet Kağıdı 32'li", "Yumuşak", "Kağıt", "paket", None, 420, 120, "tuvalet kağıdı otuz ikili"),
    ("TMZ-004", "Kağıt Havlu 12'li", "Yumuşak", "Kağıt", "paket", None, 390, 100, "havlu kağıt, rulo havlu"),
    ("BHR-001", "Tuz 750 g", "Deniz Kristali", "Baharat", "koli", 24, 310, 260, "sofra tuzu, iyotlu tuz"),
    ("BHR-002", "Pul Biber 200 g", "Deniz Kristali", "Baharat", "koli", 20, 960, 60, "kırmızı biber, pul biber"),
]

BAYILER = [
    # Kod, Bayi Adı, Yetkili, Telefon, Adres, Bölge
    ("B001", "Yıldız Market", "Murat Kaya", "0555 000 00 01", "Atatürk Cad. No:12", "Merkez"),
    ("B002", "Güneş Bakkaliyesi", "Ayşe Demir", "0555 000 00 02", "Cumhuriyet Mah. 4. Sok. No:3", "Merkez"),
    ("B003", "Kardeşler Süpermarket", "Hasan Çelik", "0555 000 00 03", "İstasyon Cad. No:45", "Sanayi"),
    ("B004", "Lezzet Durağı Kafe", "Elif Şahin", "0555 000 00 04", "Kordon Boyu No:7", "Sahil"),
    ("B005", "Ekonomi Market", "Mehmet Arslan", "0555 000 00 05", "Yeni Mah. Pazar Sok. No:9", "Yeni Mahalle"),
    ("B006", "Çamlık Büfe", "Zeynep Koç", "0555 000 00 06", "Çamlık Parkı Girişi", "Sahil"),
    ("B007", "Bereket Gıda", "Ali Yılmaz", "0555 000 00 07", "Hal Yolu No:21", "Sanayi"),
    ("B008", "Köşebaşı Bakkal", "Fatma Aydın", "0555 000 00 08", "Okul Sok. No:1", "Yeni Mahalle"),
    ("B009", "Sahil Restoran", "Emre Öztürk", "0555 000 00 09", "Kordon Boyu No:22", "Sahil"),
    ("B010", "Pınar Şarküteri", "Selin Kurt", "0555 000 00 10", "Çarşı İçi No:15", "Merkez"),
    ("B011", "Doğan Toptan Satış", "Kemal Doğan", "0555 000 00 11", "Sanayi Sitesi 3. Blok", "Sanayi"),
    ("B012", "Mutlu Market", "Gül Polat", "0555 000 00 12", "Bahçeli Mah. No:30", "Yeni Mahalle"),
]


def yaz(yol: Path, basliklar: list[str], satirlar: list[tuple]):
    kitap = openpyxl.Workbook()
    sayfa = kitap.active
    sayfa.append(basliklar)
    for s in satirlar:
        sayfa.append(list(s))
    kitap.save(yol)


if __name__ == "__main__":
    KLASOR.mkdir(exist_ok=True)
    yaz(KLASOR / "urunler.xlsx", ["Kod", "Ürün Adı", "Marka", "Kategori", "Birim", "Koli İçi", "Fiyat", "Stok", "Diğer Adlar"], URUNLER)
    yaz(KLASOR / "bayiler.xlsx", ["Kod", "Bayi Adı", "Yetkili", "Telefon", "Adres", "Bölge"], BAYILER)
    print("yazildi:", len(URUNLER), "urun,", len(BAYILER), "bayi")
