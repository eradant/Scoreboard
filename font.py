"""The two pixel fonts of docs/mockups/panel.html, and their enlargement.

A glyph is a tuple of columns, each an int with bit 0 as its top row.
"""

# 5x7: two hex digits per column.
NORMAL = {
    "0": "3E4141413E", "1": "427F40", "2": "6251494946", "3": "2241494936",
    "4": "1814127F10", "5": "2745454539", "6": "3E49494932", "7": "0171090503",
    "8": "3649494936", "9": "264949493E", " ": "000000", "!": "5F",
    '"': "070007", "%": "2313086462", "+": "08083E0808", ",": "5030",
    "-": "080808", ".": "6060", "/": "2010080402", "'": "07", ":": "3636",
    "°": "020502", "A": "7E1111117E", "B": "7F49494936", "C": "3E41414122",
    "D": "7F4141413E", "E": "7F49494941", "F": "7F09090901", "G": "3E4149497A",
    "H": "7F0808087F", "I": "417F41", "J": "2040413F01", "K": "7F08142241",
    "L": "7F40404040", "M": "7F020C027F", "N": "7F0408107F", "O": "3E4141413E",
    "P": "7F09090906", "Q": "3E4151215E", "R": "7F09192946", "S": "2649494932",
    "T": "01017F0101", "U": "3F4040403F", "V": "1F2040201F", "W": "3F4038403F",
    "X": "6314081463", "Y": "0304780403", "Z": "6151494543",
}

# 3x5: one octal digit per row, its high bit on the left.
SMALL = {
    "0": "75557", "1": "26227", "2": "71747", "3": "71717", "4": "55711",
    "5": "74717", "6": "74757", "7": "71111", "8": "75757", "9": "75717",
    "A": "25755", "B": "65656", "C": "34443", "D": "65556", "E": "74647",
    "F": "74644", "G": "34553", "H": "55755", "I": "72227", "J": "11152",
    "K": "55655", "L": "44447", "M": "57755", "N": "65555", "O": "25552",
    "P": "65644", "Q": "25563", "R": "65655", "S": "34216", "T": "72222",
    "U": "55557", "V": "55552", "W": "55775", "X": "55255", "Y": "55222",
    "Z": "71247", "-": "00700", ".": "00002", ":": "02020", "/": "11244",
    "°": "25200", "%": "51245", "+": "02720", "'": "22000", '"': "55000",
    ",": "00024", " ": "00000",
}

# size -> times the glyph is doubled. Size 0 is the small font.
_DOUBLINGS = {0: 0, 1: 0, 2: 1, 4: 2}
_cache = {}


def _columns(ch, size):
    if size:
        digits = NORMAL[ch]
        return tuple(int(digits[i:i + 2], 16) for i in range(0, len(digits), 2))
    rows = [int(digit) for digit in SMALL[ch]]
    columns = []
    for bit in (2, 1, 0):
        column = 0
        for y, row in enumerate(rows):
            column |= (row >> bit & 1) << y
        columns.append(column)
    return tuple(columns)


def _double(columns, height):
    """Twice the size, with the corners of diagonals smoothed (EPX).

    Glyphs can be enlarged one at a time: the empty column between two of them
    stays empty, and reads the same to its neighbors as an edge does.
    """
    out = []
    for x, column in enumerate(columns):
        left_column = columns[x - 1] if x else 0
        right_column = columns[x + 1] if x + 1 < len(columns) else 0
        first = second = 0
        for y in range(height):
            here = column >> y & 1
            up = column >> (y - 1) & 1 if y else 0
            down = column >> (y + 1) & 1
            left = left_column >> y & 1
            right = right_column >> y & 1
            top_left = up if left == up != down and up != right else here
            top_right = right if up == right != left and right != down else here
            low_left = left if down == left != right and left != up else here
            low_right = down if right == down != left and right != up else here
            first |= (top_left | low_left << 1) << 2 * y
            second |= (top_right | low_right << 1) << 2 * y
        out.append(first)
        out.append(second)
    return tuple(out)


def glyph(ch, size):
    """Columns of one character. One the font lacks comes out as a space."""
    if ch not in (NORMAL if size else SMALL):
        ch = " "
    key = (ch, size)
    columns = _cache.get(key)
    if columns is None:
        columns = _columns(ch, size)
        height = 7 if size else 5
        for _ in range(_DOUBLINGS[size]):
            columns = _double(columns, height)
            height *= 2
        _cache[key] = columns
    return columns
