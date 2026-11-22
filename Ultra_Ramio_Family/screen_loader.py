import os
import json

import serial.tools.list_ports
import serial
import pygame

ser = None

for port in serial.tools.list_ports.comports():
    if port.description.startswith("STM"):
        ser = serial.Serial(
            port=port.device,  # ou "/dev/ttyUSB0"
            baudrate=115200,  # doit correspondre à l'émetteur
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=0  # secondes, évite le blocage infini
        )
        print(port.device, "-", port.description)

if ser is None:
    print("Aucun STM32 trouvé.")


def send_tab_binary(tableau):
    """Envoie une map en binaire :

    - 2 cases de 4 bits par octet
    - 0xFE à la fin de chaque ligne
    - 0xFF à la fin du tableau
    """

    if ser is None:
        print("Impossible d'envoyer : STM32 non connectée.")
        return

    for row in tableau:
        for i in range(0, len(row), 2):
            first = row[i] & 0x0F

            if i + 1 < len(row):
                second = row[i + 1] & 0x0F
            else:
                second = 0

            byte = (first << 4) | second
            # print(byte , end="")

            ser.write(bytes([byte]))

        # Fin de ligne
        # print("")
        ser.write(bytes([0xFE]))

    # Fin du tableau
    ser.write(bytes([0xFF]))

    ser.flush()
    print("tableau envoyé")


CELL_SIZE = 16      # taille d'une texture d'origine en pixels
ZOOM = 3            # agrandissement (entier, pour garder des pixels nets)

VISIBLE_COLUMNS = 26    # nombre de blocs affichés en largeur
SCROLL_SPEED = 400      # vitesse de défilement (pixels écran par seconde)
FPS = 100

MODE = "fichiers"   # "fichiers" ou "spritesheet"

TEXTURES_DIR = "textures"
TEXTURES_TYPE = ".png"
# --- Mode "fichiers" : numéro -> chemin de l'image --------------------------
FILES = {
    1: "dirt",
    2: "grass",
    3: "brick",
    4: "file_block",
    5: "block",
    6: "chimney_left",
    7: "chimney_right",
    8: "chimney_left_top",
    9: "chimney_right_top",
    10: "millitary_unit",
    11: "Ramio",
    12: "Guili",
}

# --- Mode "spritesheet" : image unique, tuiles numérotées ligne par ligne ---
# (la tuile en haut à gauche = 0, celle d'à côté = 1, etc.)
SPRITESHEET = "textures/tileset.png"

# --- LEVEL -----------------------------------------------------------

LEVEL_ID = "1.2"
LEVELS_DIR = "levels"
LEVEL_BACKGROUNDS = {
    "normal": pygame.Color("#7CA3EA"),          # bleu ciel
    "underground": pygame.Color("#000000"),     # noir
    "underwater": pygame.Color("#1F4FA8"),      # bleu plus foncé
    "castle": pygame.Color("#000000"),          # noir encore
}
LEVEL_TYPES = tuple(LEVEL_BACKGROUNDS)


def load_level(level_id):
    path = os.path.join(LEVELS_DIR, f"{level_id}.json")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    level_type = data.get("level_type", "normal")
    if level_type not in LEVEL_TYPES:
        raise ValueError(f"{path} : level_type '{level_type}' inconnu "
                         f"(attendu : {', '.join(LEVEL_TYPES)})")

    tiles = data.get("tiles")
    if not tiles or not all(isinstance(r, list) for r in tiles):
        raise ValueError(f"{path} : 'tiles' doit etre une liste de lignes")
    return level_type, tiles


car_col = 3
car_row = 3
car_col_offset, car_row_offset = 0, 0


def scale_up(surface):
    """Agrandit sans lissage : transform.scale = plus proche voisin,
    donc les pixels restent nets (ne PAS utiliser smoothscale)."""
    size = CELL_SIZE * ZOOM
    return pygame.transform.scale(surface, (size, size))


def load_files(level_type):
    """Charge une image PNG par numéro de texture."""
    textures = {}
    path_end = ""
    if level_type != "normal":
        path_end = "_"+level_type
    path_end += TEXTURES_TYPE
    for number, path in FILES.items():
        if path.startswith("chi"):
            path += TEXTURES_TYPE
        else: path += path_end
        img = pygame.image.load(os.path.join(TEXTURES_DIR, path)).convert_alpha()  # garde la transparence
        if img.get_size() != (CELL_SIZE, CELL_SIZE):
            print(f"Attention : {path} fait {img.get_size()}, "
                  f"attendu {CELL_SIZE}x{CELL_SIZE}")
            img = pygame.transform.scale(img, (CELL_SIZE, CELL_SIZE))
        textures[number] = scale_up(img)
    return textures


def load_spritesheet(level_type):
    """Découpe une image unique en tuiles 16x16, numérotées ligne par ligne."""
    sheet = pygame.image.load(os.path.join(TEXTURES_DIR, SPRITESHEET)).convert_alpha()
    width, height = sheet.get_size()
    textures = {}
    number = 0
    for y in range(0, height - CELL_SIZE + 1, CELL_SIZE):
        for x in range(0, width - CELL_SIZE + 1, CELL_SIZE):
            tuile = sheet.subsurface((x, y, CELL_SIZE, CELL_SIZE))
            textures[number] = scale_up(tuile)
            number += 1
    return textures


def draw(screen, board, textures, scroll_x, background):
    """Dessine uniquement les colonnes visibles, décalées de scroll_x pixels."""
    screen.fill(background)
    size = CELL_SIZE * ZOOM

    first_column = scroll_x // size      # première colonne (partiellement) visible
    offset = scroll_x % size             # décalage en pixels de cette colonne
    last_column = first_column + VISIBLE_COLUMNS + 1   # +1 : colonne coupée à droite

    for line, row in enumerate(board):
        for column in range(first_column, min(last_column + 1, len(row))):
            number = row[column]
            if not number:
                continue
            position = ((column - first_column) * size - offset, line * size)
            texture = textures.get(number)
            if texture is None:
                # Numéro sans texture : case magenta pour repérer l'erreur
                pygame.draw.rect(screen, (255, 0, 255), (*position, size, size))
            else:
                screen.blit(texture, position)
    draw_Ramio_Guili(screen, textures, scroll_x)


def draw_Ramio_Guili(screen, textures, offset):
    size = CELL_SIZE * ZOOM
    position = ((car_col*size) + car_col_offset - offset, (15-car_row)*size - car_row_offset)
    texture = textures.get(11)
    screen.blit(texture, position)


def main():
    global car_col, car_row, car_col_offset, car_row_offset
    pygame.init()

    level_type, level = load_level(LEVEL_ID)
    background = LEVEL_BACKGROUNDS[level_type]
    print(f"Niveau {LEVEL_ID} ({level_type})")

    size = CELL_SIZE * ZOOM
    total_columns = max(len(r) for r in level)
    width = VISIBLE_COLUMNS * size
    height = len(level) * size
    max_scroll = max(0, (total_columns - VISIBLE_COLUMNS) * size)

    screen = pygame.display.set_mode((width, height))
    pygame.display.set_caption("ULTRA RAMIO FAMILY")

    # convert_alpha() a besoin que la fenêtre existe : on charge après set_mode
    textures = load_files(level_type) if MODE == "fichiers" else load_spritesheet(level_type)

    # Envoi du niveau à la STM32
    send_tab_binary(level)

    clock = pygame.time.Clock()
    scroll_x = 0.0   # position de la "caméra" en pixels écran
    running = True
    while running:
        dt = clock.tick(FPS) / 1000   # durée de l'image précédente en secondes

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        if ser is not None:
            data = ser.read(4)
            if len(data) == 4:
                car_col = data[0]
                car_row = data[1]
                car_col_offset = data[2]*ZOOM
                car_row_offset = data[3]*ZOOM

        ramio_world_x = car_col * size + car_col_offset     # Position de Ramio dans le monde, en pixels
        screen_center_x = width / 2                         # Position du milieu de l'écran
        screen_quarter_x = width / 4                        # Position du quart de l'écran
        ramio_screen_x = ramio_world_x - scroll_x           # Position de Ramio à l'écran

        if ramio_screen_x > screen_center_x:
            scroll_x = ramio_world_x - screen_center_x
        if ramio_screen_x < screen_quarter_x:
            scroll_x = ramio_world_x - screen_quarter_x

        scroll_x = max(0, scroll_x)
        scroll_x = min(scroll_x, max_scroll)

        keys = pygame.key.get_pressed()
        if keys[pygame.K_LEFT]:
            scroll_x -= SCROLL_SPEED * dt
        scroll_x = max(0, min(scroll_x, max_scroll))   # reste dans le niveau

        draw(screen, level, textures, int(scroll_x), background)
        pygame.display.flip()

    if ser is not None and ser.is_open:
        ser.close()
    pygame.quit()


if __name__ == "__main__":
    main()
