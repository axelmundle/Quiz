"""Gemeinsame Regeln für die Schwierigkeit von Bildern (Gegenstände, Tiere …): wie gut erkennt man es auf einem Foto?"""
import re

# Dinge, die praktisch jedes Kind auf einem Foto erkennt -> Stufe 1
LEICHT = set('''
Apfel Banane Birne Erdbeere Kirsche Orange Zitrone Weintraube Ananas Wassermelone Melone Pfirsich Kiwi Mango Pflaume Himbeere Kokosnuss
Tomate Gurke Karotte Möhre Kartoffel Zwiebel Knoblauch Paprika Salat Brokkoli Blumenkohl Mais Kürbis Pilz Erbse Bohne Radieschen Aubergine Zucchini
Brot Brötchen Brezel Käse Butter Ei Milch Honig Pizza Nudeln Spaghetti Reis Pommes frites Hamburger Hotdog Wurst Schnitzel Pfannkuchen Waffel Kuchen Torte
Keks Schokolade Bonbon Eis Speiseeis Popcorn Croissant Donut Suppe Joghurt Müsli Würstchen Sandwich Toast Döner Kebab Sushi Lasagne Muffin
Wasser Kaffee Tee Saft Orangensaft Apfelsaft Bier Wein Cola Limonade Kakao
Hund Katze Hauskatze Haushund Pferd Hauspferd Kuh Hausrind Schwein Hausschwein Schaf Ziege Huhn Haushuhn Ente Gans Hase Kaninchen Maus Hausmaus
Löwe Tiger Elefant Giraffe Zebra Affe Gorilla Bär Braunbär Eisbär Wolf Fuchs Rotfuchs Igel Eichhörnchen Hirsch Reh Känguru Koala Panda Großer Panda Nashorn Flusspferd Kamel
Delfin Wal Hai Pinguin Eule Adler Papagei Taube Schwan Storch Flamingo Pfau Spatz Amsel Rabe Krähe
Frosch Schildkröte Krokodil Schlange Eidechse Fisch Goldfisch Biene Schmetterling Marienkäfer Spinne Ameise Schnecke Libelle Fliege Mücke Wespe Hummel Qualle Krebs Krabbe Hummer Seestern Tintenfisch
Rose Tulpe Sonnenblume Gänseblümchen Löwenzahn Kaktus Baum Tanne Palme Eiche Birke Kastanie
Auto Fahrrad Motorrad Bus Lastkraftwagen Lkw Traktor Zug Eisenbahn Straßenbahn Flugzeug Hubschrauber Schiff Boot Segelboot Rakete Roller Kinderwagen Krankenwagen Feuerwehrauto Polizeiauto Taxi Bagger Kran Skateboard U-Boot Heißluftballon
Hammer Säge Schraubenzieher Schraubendreher Zange Axt Schaufel Spaten Besen Schere Bohrmaschine Leiter Pinsel Nagel Schraube
Gitarre Klavier Geige Violine Trompete Flöte Blockflöte Trommel Schlagzeug Harfe Saxophon Akkordeon Mundharmonika Xylophon Triangel
Tisch Stuhl Bett Sofa Lampe Schrank Kühlschrank Waschmaschine Toaster Staubsauger Fernseher Uhr Wecker Spiegel Kerze Teller Tasse Gabel Löffel Messer Topf Pfanne Glas Flasche Kissen Regenschirm Schlüssel Brille Telefon Handy Smartphone Computer Laptop Tastatur Buch Bleistift Kugelschreiber Füller Radiergummi Lineal Koffer Rucksack Tasche Korb Eimer Badewanne Toilette Zahnbürste Kamm Seife Handtuch
Ball Fußball Basketball Tennisball Puppe Teddybär Drachen Würfel Kreisel Jo-Jo Schaukel Rutsche Luftballon Murmel Bauklotz Lego Spielkarte Schachbrett Seil Springseil
Hose Jeans Hemd T-Shirt Pullover Jacke Mantel Kleid Rock Socke Schuh Stiefel Sandale Mütze Hut Schal Handschuh Krawatte Gürtel Badeanzug Bikini
Tennisschläger Ski Schlittschuh Snowboard Fußballtor Hantel Golfschläger Helm Surfbrett Rollschuh
Haus Burg Schloss Kirche Leuchtturm Brücke Turm Windmühle Pyramide Zelt Iglu Eiffelturm Freiheitsstatue Brandenburger Tor Kolosseum Big Ben
'''.split())
LEICHT |= {'Pommes frites', 'Großer Panda', 'Brandenburger Tor', 'Big Ben'}
SCHWER_KAT = {'Fahrzeuge': 3, 'Bauwerke & Sehenswürdigkeiten': 3, 'Pilze': 3, 'Insekten': 3, 'Fische': 3, 'Reptilien & Amphibien': 3, 'Pflanzen & Blumen': 3,
              'Vögel': 3, 'Essen & Gerichte': 3, 'Getränke': 3, 'Kleidung': 2, 'Obst & Gemüse': 2, 'Säugetiere': 2}


def stufe(name, kat, alt):
    """alt = Stufe nach Bekanntheit (1–10). Liefert die Stufe nach Erkennbarkeit."""
    if name in LEICHT:
        return 1
    s = max(alt, 2)  # Stufe 1 nur für die Liste oben
    fach = bool(re.search(r'\d', name)) or len(name) > 16 or ' ' in name or '-' in name.strip('-')
    if fach:
        s = max(s, 4)
    s = max(s, SCHWER_KAT.get(kat, 2))
    return min(10, s)


# Nichts für einen Spieleabend mit Familie und Gemeinde: Sexuelles, Waffen, Drogen, Militär
SPERRE = re.compile(r'\bsex(?!tant|tett)|sexspiel|sexpuppe|sexrobot|sexmaschine|dildo|vibrator|kondom|porno|erotik|bdsm|fetisch|bordell|prostitu|strap.?on|penis|vagina|'
                    r'waffe(?!l)|gewehr|pistole|revolver|bombe\b|granate|landmine|munition|patrone\b|maschinenpistole|mörser|haubitze|kanone(?!n?kugelbaum)|'
                    r'panzer|kampfflugzeug|jagdflugzeug|bomber|kriegsschiff|flugzeugträger|zerstörer|fregatte|torpedo(?!-makrele)|'
                    r'kokain|heroin|cannabis|marihuana|haschisch|crystal meth|ecstasy|opium|\blsd\b|zigarette|\btabak|shisha|'
                    r'butt.?plug|tanga|dessous|reizwäsche|\bss-|krieg|sturmabzeichen|winterschlacht|ritterkreuz|eisernes kreuz|militär|\bmig-|mikojan|suchoi|eurofighter|kampfjet|'
                    r'galgen|guillotine|folter|hakenkreuz|abrams|leopard 2|messerschmitt|stuka|kalaschnikow|\buzi\b|\bglock\b|\bsarg\b', re.I)


def erlaubt(name):
    return not SPERRE.search(name)
