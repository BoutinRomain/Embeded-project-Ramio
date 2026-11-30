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


def send_tab_fullbyte(tableau):
    print(tableau)
    if ser is None:
        print("Impossible d'envoyer : STM32 non connectée.")
        return

    for row in tableau:
        for i in range(0, len(row), 1):
            # print(byte , end="")
            byte = row[i]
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
FPS = 100

TEXTURES_DIR = "textures"
TEXTURES_TYPE = ".png"
# --- Mode "fichiers" : numéro -> chemin de l'image --------------------------
BLOCK_FILES = {
    1: "dirt",
    2: "grass",
    3: "brick",
    4: "file_block",
    5: "block",
    6: "chimney_left",
    7: "chimney_right",
    8: "chimney_left_top",
    9: "chimney_right_top",
    11: "Ramio",
    12: "Guili",
    13: "Ramio_big",
    14: "Guili_big",
}

ENTITY_FILES = {
    0: "millitary_unit",
    1: "Guili_big",
    16: "protein"
}

# --- Mode "spritesheet" : image unique, tuiles numérotées ligne par ligne ---
# (la tuile en haut à gauche = 0, celle d'à côté = 1, etc.)
SPRITESHEET = "textures/tileset.png"

# --- LEVEL -----------------------------------------------------------

LEVEL_ID = "1.1"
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
    entities = data.get("entities", [])
    blocks = data.get("blocks", [])
    return level_type, tiles, entities, blocks


NB_PLAYERS = 2
# Joueur 0 = Ramio, joueur 1 = Guili (ordre identique a la trame envoyee par la STM32)
players = [{"col": 3, "row": 3, "col_off": 0, "row_off": 0, "size": 0}
           for _ in range(NB_PLAYERS)]
local_id = 0    # joueur controle par CETTE carte (la camera le suit)


def scale_up(surface, mult):
    """Agrandit sans lissage : transform.scale = plus proche voisin,
    donc les pixels restent nets (ne PAS utiliser smoothscale)."""
    size = CELL_SIZE * ZOOM
    return pygame.transform.scale(surface, (size, size*mult))


def load_texture(name, path_end):
    path = name + (TEXTURES_TYPE if (name.startswith("chi") or name.startswith("Ra") or name.startswith("Gu")) else path_end)
    img = pygame.image.load(os.path.join(TEXTURES_DIR, path)).convert_alpha()
    mult = 1
    if path.startswith("Ra") or path.startswith("Gu"):
        mult = 2
    img = pygame.transform.scale(img, (CELL_SIZE, CELL_SIZE * mult))
    return scale_up(img, mult)


def load_files(level_type):
    """Charger les textures des blocs et entités."""
    path_end = ("_" + level_type if level_type != "normal" else "") + TEXTURES_TYPE
    textures = {n: load_texture(name, path_end) for n, name in BLOCK_FILES.items()}
    entity_textures = {t: load_texture(name, path_end) for t, name in ENTITY_FILES.items()}
    return textures, entity_textures


def draw(screen, board, textures, entities, entity_textures, scroll_x, background):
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
    draw_entities(screen, entities, entity_textures, scroll_x)
    draw_players(screen, textures, scroll_x)


def draw_entities(screen, entities, entity_textures, scroll_x):
    size = CELL_SIZE * ZOOM
    for etype, x, y, offset_x, offset_y in entities:
        texture = entity_textures.get(etype)
        world_x = x * size + offset_x * ZOOM
        screen_x = world_x - scroll_x

        if screen_x < -size or screen_x > screen.get_width():
            continue   # hors écran

        height = texture.get_height() if texture else size
        screen_y = (16 - y) * size - height - offset_y * ZOOM

        if texture is None:
            pygame.draw.rect(screen, (255, 0, 255), (screen_x, screen_y, size, size))
        else:
            screen.blit(texture, (screen_x, screen_y))


def draw_players(screen, textures, offset):
    size = CELL_SIZE * ZOOM
    for pid, p in enumerate(players):
        if pid == 0:
            texture = textures.get(13 if p["size"] else 11)   # Ramio
        else:
            texture = textures.get(14 if p["size"] else 12)   # Guili
        position = ((p["col"] * size) + p["col_off"] - offset,
                    (15 - p["row"]) * size - p["row_off"] - size)
        screen.blit(texture, position)


def main():
    global local_id
    pygame.init()

    level_type, level, entities, blocks = load_level(LEVEL_ID)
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
    textures, entity_textures = load_files(level_type)

    # Envoi du niveau à la STM32
    send_tab_binary(level)
    send_tab_fullbyte(entities)
    send_tab_fullbyte(blocks)

    clock = pygame.time.Clock()
    scroll_x = 0.0   # position de la "caméra" en pixels écran
    running = True
    nb_entities = len(entities)
    # Score(1) + id local(1) + 5 octets par joueur + 4 octets par entité + compteur de blocs(1)
    player_bytes = 2 + 5 * NB_PLAYERS
    frame_size = player_bytes + 4 * nb_entities + 1
    score = 0
    rx_buffer = bytearray()
    specials = []

    entity_types = [e[0] for e in entities]
    entity_pos = [(e[1], e[2], e[3], 0) for e in entities]

    while running:
        dt = clock.tick(FPS) / 1000   # durée de l'image précédente en secondes

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        if ser is not None:
            rx_buffer += ser.read(ser.in_waiting or 1)

            # On traite toutes les trames complètes reçues ; on garde la plus récente
            while len(rx_buffer) >= frame_size:
                block_modified = rx_buffer[frame_size - 1]
                blocks_end = frame_size + 2 * block_modified

                # il faut au moins l'octet du compteur de specials
                if len(rx_buffer) < blocks_end + 1:
                    break
                special_count = rx_buffer[blocks_end]
                total = blocks_end + 1 + 5 * special_count
                if len(rx_buffer) < total:
                    break

                frame = rx_buffer[:total]
                del rx_buffer[:total]

                # --- Score + joueur local ---
                score = frame[0]
                local_id = frame[1]

                # --- Joueurs : 5 octets chacun (col, row, sub_x, sub_y, size) ---
                for pid in range(NB_PLAYERS):
                    base = 2 + 5 * pid
                    players[pid]["col"] = frame[base]
                    players[pid]["row"] = frame[base + 1]
                    players[pid]["col_off"] = frame[base + 2] * ZOOM
                    players[pid]["row_off"] = frame[base + 3] * ZOOM
                    players[pid]["size"] = frame[base + 4]

                # --- Entités : 4 octets chacune ---
                for i in range(nb_entities):
                    base = player_bytes + 4 * i
                    entity_pos[i] = (frame[base], frame[base + 1],
                                     frame[base + 2], frame[base + 3])

                # --- Blocs modifiés ---
                for i in range(block_modified):
                    base = frame_size + 2 * i
                    x, y = frame[base], frame[base + 1]
                    print("bloc modifié :", x, y)
                    if level[y][x] == 4:
                        level[y][x] = 5
                    else:
                        level[y][x] = 0

                # --- Specials : 5 octets chacun (type, x, y, offset_x, offset_y) ---
                specials = [tuple(frame[blocks_end + 1 + 5 * i: blocks_end + 6 + 5 * i])
                        for i in range(special_count)]

        me = players[local_id]                              # la caméra suit le joueur de CETTE carte
        ramio_world_x = me["col"] * size + me["col_off"]    # Position du joueur dans le monde, en pixels
        screen_center_x = width / 2                         # Position du milieu de l'écran
        screen_quarter_x = width / 4                        # Position du quart de l'écran
        ramio_screen_x = ramio_world_x - scroll_x           # Position de Ramio à l'écran

        if ramio_screen_x > screen_center_x:
            scroll_x = ramio_world_x - screen_center_x
        if ramio_screen_x < screen_quarter_x:
            scroll_x = ramio_world_x - screen_quarter_x

        scroll_x = max(0, min(scroll_x, max_scroll))   # reste dans le niveau

        entities = [(entity_types[i], *entity_pos[i]) for i in range(nb_entities)]
        draw(screen, level, textures, entities + specials, entity_textures, int(scroll_x), background)
        pygame.display.flip()

    if ser is not None and ser.is_open:
        ser.close()
    pygame.quit()


if __name__ == "__main__":
    main()