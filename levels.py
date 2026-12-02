"""Six authored DAG adventures and their physical corridor layouts."""
from dataclasses import dataclass

from dungeon_data import DungeonGraph, DungeonLevel, default_level


@dataclass(frozen=True)
class Adventure:
    number: int
    title: str
    difficulty: str
    description: str
    level: DungeonLevel
    rooms: dict
    paths: dict
    signposts: dict
    theme: str


KEEP_ROOMS = {
    0:(110,375,"THE DESCENT"),1:(330,210,"LOST ARCHIVE"),
    2:(330,530,"FUNGAL HOLLOW"),3:(565,165,"SILENT CRYPT"),
    4:(565,375,"GILDED VAULT"),5:(565,605,"CRYSTAL GROTTO"),
    6:(810,375,"WARDEN'S SHRINE"),7:(1010,375,"THE RIFT")}
KEEP_PATHS = {
    (0,1):((110,375),(110,210),(330,210)),
    (0,2):((110,375),(110,530),(330,530)),
    (1,3):((330,210),(445,210),(445,165),(565,165)),
    (1,4):((330,210),(330,375),(565,375)),
    (2,4):((330,530),(330,445),(565,445),(565,375)),
    (2,5):((330,530),(445,530),(445,605),(565,605)),
    (3,6):((565,165),(810,165),(810,375)),
    (4,6):((565,375),(810,375)),
    (5,6):((565,605),(810,605),(810,375)),(6,7):((810,375),(1010,375))}
KEEP_SIGNS={(0,1):(110,280),(0,2):(110,465),(1,3):(445,185),
            (1,4):(330,305),(2,4):(450,445),(2,5):(445,575),
            (3,6):(700,165),(4,6):(700,375),(5,6):(700,605),(6,7):(910,375)}

EMBER_ROOMS={0:(105,375,"ASHEN GATE"),1:(320,180,"BONE LIBRARY"),
    2:(320,375,"CINDER HALL"),3:(320,570,"DROWNED CELL"),4:(565,180,"ROYAL TOMB"),
    5:(565,375,"EMBER VAULT"),6:(565,570,"SMUGGLER'S DEN"),
    7:(805,375,"FIRE WARD"),8:(1010,375,"EMBER RIFT")}
EMBER_PATHS={
    (0,1):((105,375),(105,180),(320,180)),
    (0,2):((105,375),(320,375)),(0,3):((105,375),(105,570),(320,570)),
    (1,4):((320,180),(565,180)),
    (1,5):((320,180),(320,285),(565,285),(565,375)),
    (2,5):((320,375),(565,375)),
    (2,6):((320,375),(320,465),(565,465),(565,570)),
    (3,6):((320,570),(565,570)),
    (4,7):((565,180),(805,180),(805,375)),
    (5,7):((565,375),(805,375)),
    (6,7):((565,570),(805,570),(805,375)),(7,8):((805,375),(1010,375))}
EMBER_SIGNS={(0,1):(105,280),(0,2):(215,375),(0,3):(105,475),
    (1,4):(440,180),(1,5):(440,285),(2,5):(440,375),(2,6):(440,465),
    (3,6):(440,570),(4,7):(690,180),(5,7):(690,375),(6,7):(690,570),(7,8):(910,375)}

ASTRAL_ROOMS={0:(95,375,"STARFALL GATE"),1:(300,170,"MOON ARCHIVE"),
    2:(300,375,"MIRROR HALL"),3:(300,580,"ABYSSAL WELL"),4:(515,170,"ORACLE'S TOMB"),
    5:(515,375,"PRISM VAULT"),6:(515,580,"STELLAR CACHE"),
    7:(755,230,"NORTH SENTINEL"),8:(755,525,"SOUTH SENTINEL"),9:(1010,375,"ASTRAL RIFT")}
ASTRAL_PATHS={
    (0,1):((95,375),(95,170),(300,170)),(0,2):((95,375),(300,375)),
    (0,3):((95,375),(95,580),(300,580)),(1,4):((300,170),(515,170)),
    (2,5):((300,375),(515,375)),(3,6):((300,580),(515,580)),
    (4,5):((515,170),(515,375)),(4,7):((515,170),(755,170),(755,230)),
    (5,6):((515,375),(515,580)),(5,7):((515,375),(640,375),(640,230),(755,230)),
    (6,8):((515,580),(650,580),(650,525),(755,525)),
    (7,8):((755,230),(755,525)),(7,9):((755,230),(1010,230),(1010,375)),
    (8,9):((755,525),(1010,525),(1010,375))}
ASTRAL_SIGNS={(0,1):(95,275),(0,2):(200,375),(0,3):(95,475),
    (1,4):(405,170),(2,5):(405,375),(3,6):(405,580),(4,5):(515,270),
    (4,7):(635,170),(5,6):(515,480),(5,7):(640,300),
    (6,8):(650,550),(7,8):(755,385),(7,9):(900,230),(8,9):(900,525)}

def grid_adventure(number, title, difficulty, description, theme, budget, target, chambers, edges):
    """Build straight corridors and centered cost plaques from authored grid positions."""
    rooms = {
        room: (120 + column * 220, 170 + row * 205, name)
        for room, (column, row, name, _) in enumerate(chambers)
    }
    paths = {(u, v): (rooms[u][:2], rooms[v][:2]) for u, v, _ in edges}
    signs = {edge: ((x1 + x2) // 2, (y1 + y2) // 2)
             for edge, ((x1, y1), (x2, y2)) in paths.items()}
    graph = DungeonGraph(tuple(reward for _, _, _, reward in chambers), edges)
    level = DungeonLevel(graph, 0, len(rooms) - 1, budget, target)
    return Adventure(number, title, difficulty, description, level, rooms, paths, signs, theme)


def staggered_layout(adventure, offsets, *, column_gap, row_gap):
    """Offset rooms and bend corridors while keeping each doorway on its original wall."""
    rooms = {
        room: (x + dx + column_gap * ((x - 120) // 220),
               y + dy + row_gap * ((y - 170) // 205 - 1), name)
        for (room, (x, y, name)), (dx, dy) in zip(adventure.rooms.items(), offsets)
    }
    paths, signs = {}, {}
    for edge, ((old_x, _), (old_end_x, _)) in adventure.paths.items():
        start, end = (rooms[room][:2] for room in edge)
        x, y = start
        end_x, end_y = end
        if old_x != old_end_x:
            bend = (x + end_x) // 2
            paths[edge] = (start, (bend, y), (bend, end_y), end) if y != end_y else (start, end)
            signs[edge] = (bend, y)
        else:
            bend = (y + end_y) // 2
            paths[edge] = (start, (x, bend), (end_x, bend), end) if x != end_x else (start, end)
            signs[edge] = (x, bend)
    return Adventure(adventure.number, adventure.title, adventure.difficulty,
                     adventure.description, adventure.level, rooms, paths, signs, adventure.theme)


ADVENTURES=(
    Adventure(1,"The Sunken Keep","APPRENTICE","Learn the price of a passage and find the lost vault.",
              default_level(),KEEP_ROOMS,KEEP_PATHS,KEEP_SIGNS,"keep"),
    Adventure(2,"Ember Catacombs","EXPLORER","Three branches conceal a narrow route through the ashes.",
        DungeonLevel(DungeonGraph((0,4,12,12,8,18,24,6,0),
            ((0,1,2),(0,2,3),(0,3,4),(1,4,3),(1,5,4),(2,5,2),
             (2,6,4),(3,6,3),(4,7,3),(5,7,3),(6,7,2),(7,8,2))),0,8,12,42),
        EMBER_ROOMS,EMBER_PATHS,EMBER_SIGNS,"ember"),
    Adventure(3,"Astral Citadel","PATHFINDER","Chain the prism vault and stellar cache before the final rift.",
        DungeonLevel(DungeonGraph((0,4,12,16,6,18,24,8,10,0),
            ((0,1,2),(0,2,3),(0,3,3),(1,4,2),(2,5,2),(3,6,3),(4,5,1),
             (4,7,3),(5,6,2),(5,7,9),(6,8,3),(7,8,1),(7,9,3),(8,9,4))),0,9,14,55),
        ASTRAL_ROOMS,ASTRAL_PATHS,ASTRAL_SIGNS,"astral"),
    staggered_layout(grid_adventure(4, "Saltglass Harbor", "PILOT", "Circle the dry docks to pay the harbor toll.",
        "harbor", 10, 24, (
            (0,1,"TIDE GATE",0), (1,1,"DRY DOCK",8), (1,0,"PEARL MILL",12),
            (2,1,"ROPE WALK",4), (2,0,"SALT CRANE",6), (1,2,"BALLAST HOLD",18),
            (2,2,"BILGE PUMP",2), (0,2,"SUNKEN PIER",4), (3,1,"SHIPYARD",8),
            (3,0,"SAIL LOFT",1), (0,0,"HARBOR RIFT",0)),
        ((0,10,1),(0,1,2),(0,7,1),(1,2,2),(2,10,2),(1,3,3),(3,4,2),
         (4,2,1),(1,5,8),(5,6,1),(6,3,1),(3,8,4),(8,9,2),(4,9,1),(7,5,1))),
        ((-11,14),(5,-25),(24,16),(-9,20),(11,-8),(29,4),
         (15,20),(-3,-11),(33,-27),(7,5),(-16,-8)), column_gap=68, row_gap=18),
    staggered_layout(grid_adventure(5, "Copper Foundry", "SMELTER", "Carry copper through the furnace or turn at the press.",
        "copper", 13, 32, (
            (0,2,"ORE LIFT",0),(1,2,"FEED BELT",4),(0,1,"COPPER SEAM",17),
            (1,1,"DIE PRESS",10),(2,1,"FURNACE",16),(2,0,"CASTING BAY",8),
            (2,2,"SLAG VAT",30),(3,1,"COOLING BED",5),(3,0,"AIR SHAFT",1),
            (0,0,"BLIND DRIFT",3),(1,0,"FOUNDRY RIFT",0)),
        ((0,1,2),(0,2,2),(2,9,1),(2,3,2),(1,3,3),(3,10,2),(3,4,3),
         (4,5,3),(5,10,2),(1,6,11),(6,4,3),(4,7,4),(7,8,2),(8,5,3))),
        ((-10,26),(17,-16),(1,-24),(-13,15),(23,-8),(10,28),
         (35,14),(43,24),(18,-8),(-15,7),(25,-9)), column_gap=68, row_gap=18),
    grid_adventure(6, "Winter Observatory", "ASTRONOMER", "Climb the ice terraces and choose where to cross the ridge.",
        "frost", 16, 40, (
            (0,0,"SNOW GATE",0),(1,0,"LENS HALL",8),(2,0,"ICE MIRROR",8),
            (3,0,"STAR CHART",14),(4,0,"EAST DOME",14),(0,1,"FROZEN WELL",2),
            (1,1,"MERIDIAN",6),(2,1,"MOON VAULT",22),(3,1,"SPECTROGRAPH",6),
            (4,2,"ZENITH LIFT",8),(1,2,"CREVASSE",1),(2,2,"ICE STORE",24),
            (3,2,"SOUTH DOME",2),(4,1,"POLAR RIFT",0)),
        ((0,1,2),(0,5,1),(5,6,2),(1,2,2),(1,6,2),(2,3,2),(2,7,2),
         (3,4,2),(4,13,2),(3,8,3),(6,10,1),(6,7,2),(7,8,2),(7,11,10),
         (11,12,3),(8,13,2),(8,12,5),(9,13,2),(12,9,1))))


def adventure_for_level(level):
    """Diagnostic variants may change resources while retaining a map topology."""
    topology={(u,v) for u,v,_ in level.graph.edges}
    for adventure in ADVENTURES:
        if level.graph.room_count==len(adventure.rooms) and topology==set(adventure.paths):
            return adventure
    raise ValueError("No authored visual layout matches this dungeon topology.")


def get_adventure(number):
    if type(number) is not int or not 1<=number<=len(ADVENTURES):
        raise ValueError(f"Level must be between 1 and {len(ADVENTURES)}.")
    return ADVENTURES[number-1]
