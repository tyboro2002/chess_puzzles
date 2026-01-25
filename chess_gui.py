import pygame
import chess
import os

from datasets import load_dataset
import pandas as pd

OPENING = "London System"  # "Sicilian Defense"
MODE_PUZZLE = "Puzzle Mode"
MODE_OPENING = "Opening Drill"
MODES = [MODE_PUZZLE, MODE_OPENING]

# extra constants
MIN_MOVES = 1
MAX_MOVES = 7
DEFAULT_MOVES = 4

# Pygame GUI Constants
SQUARE_SIZE = 80
BOARD_SIZE = SQUARE_SIZE * 8
WINDOW_WIDTH = BOARD_SIZE + 300  # Extra space for info panel
WINDOW_HEIGHT = BOARD_SIZE + 100

# Colors
WHITE = (240, 217, 181)
BLACK = (181, 136, 99)
HIGHLIGHT = (186, 202, 68)
MOVE_HINT = (246, 246, 105, 128)
BG_COLOR = (49, 46, 43)
TEXT_COLOR = (255, 255, 255)
BUTTON_COLOR = (70, 70, 70)
BUTTON_HOVER = (100, 100, 100)
CORRECT_COLOR = (106, 168, 79)
INCORRECT_COLOR = (204, 51, 51)
WRONG_MOVE_COLOR = (255, 200, 100)
HINT_MOVE_COLOR = (120, 200, 255)
COORD_COLOR = (100, 100, 100)
INFO_COLOR = (200, 200, 200)

# Fonts
LARGE = 72
MEDIUM = 36
SMALL = 24
COORD = 20
INFO = 18
DEPTH = 20

# Distances
BOARD_TO_BUTTONS = 20


def _load_piece_images():
    """Load all piece images from the assets folder."""
    pieces = {}
    piece_names = {
        'P': 'pawn-w', 'N': 'knight-w', 'B': 'bishop-w',
        'R': 'rook-w', 'Q': 'queen-w', 'K': 'king-w',
        'p': 'pawn-b', 'n': 'knight-b', 'b': 'bishop-b',
        'r': 'rook-b', 'q': 'queen-b', 'k': 'king-b'
    }

    # Get the directory where this script is located
    script_dir = os.path.dirname(os.path.abspath(__file__))
    assets_path = os.path.join(script_dir, 'assets', 'pieces')

    for symbol, name in piece_names.items():
        image_path = os.path.join(assets_path, f'{name}.png')
        try:
            image = pygame.image.load(image_path)
            # Scale the image to fit the square (with some padding)
            image = pygame.transform.smoothscale(image, (int(SQUARE_SIZE * 0.85), int(SQUARE_SIZE * 0.85)))
            pieces[symbol] = image
        except Exception as e:
            print(f"Warning: Could not load image for {name}: {e}")
            pieces[symbol] = None

    return pieces


def square_to_coords(square):
    """Convert chess square to pixel coordinates."""
    file = chess.square_file(square)
    rank = chess.square_rank(square)
    x = file * SQUARE_SIZE
    y = (7 - rank) * SQUARE_SIZE
    return x, y


def coords_to_square(x, y):
    """Convert pixel coordinates to chess square."""
    if x < 0 or x >= BOARD_SIZE or y < 0 or y >= BOARD_SIZE:
        return None
    file = x // SQUARE_SIZE
    rank = 7 - (y // SQUARE_SIZE)
    return chess.square(file, rank)


class ChessGUI:
    """GUI for the chess puzzle using Pygame."""

    def __init__(self):
        self.opening = OPENING
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Chess Puzzle Trainer")

        # Opening
        self.ds = None
        self.df = None
        self.filtered_moves = None
        # Load the dataset immediately to avoid lag later
        print("Loading openings dataset...")
        self.ds = load_dataset("Lichess/chess-openings", split="train")
        self.df = pd.DataFrame(self.ds)
        self.filtered_moves = self.get_variations(self.opening)
        print("Ready!")

        # Fonts
        self.font_large = pygame.font.Font(None, LARGE)
        self.font_medium = pygame.font.Font(None, MEDIUM)
        self.font_small = pygame.font.Font(None, SMALL)
        self.coord_font = pygame.font.Font(None, COORD)
        self.info_font = pygame.font.Font(None, INFO)
        self.depth_label_font = pygame.font.Font(None, DEPTH)

        # Load piece images
        self.piece_images = _load_piece_images()

        # Game state
        self.board = None
        self.solution = None
        self.move_index = 0
        self.selected_square = None
        self.dragging_piece = None
        self.drag_pos = None
        self.legal_moves_from_square = []
        self.message = ""
        self.message_color = TEXT_COLOR
        self.puzzle_solved = False
        self.game_info = {}
        self.hint_move = None  # Store the expected move to highlight when wrong
        self.hint_piece_square = None  # Store square to highlight when hint is requested
        self.puzzle_depth = DEFAULT_MOVES  # Default puzzle depth (moves back from checkmate)

        self.current_mode_index = 0

        # Button rectangles
        self.mode_button = pygame.Rect(BOARD_SIZE + BOARD_TO_BUTTONS, 200, 260, 50)
        self.quit_button = pygame.Rect(BOARD_SIZE + BOARD_TO_BUTTONS, 270, 260, 50)
        self.next_button = pygame.Rect(BOARD_SIZE + BOARD_TO_BUTTONS, 340, 260, 50)
        self.hint_button = pygame.Rect(BOARD_SIZE + BOARD_TO_BUTTONS, 410, 260, 50)
        self.solution_button = pygame.Rect(BOARD_SIZE + BOARD_TO_BUTTONS, 480, 260, 50)

        # Depth control rectangles
        self.depth_slider_rect = pygame.Rect(BOARD_SIZE + BOARD_TO_BUTTONS, BOARD_SIZE + 50, 260, 10)
        self.depth_minus_button = pygame.Rect(BOARD_SIZE + BOARD_TO_BUTTONS, BOARD_SIZE + 20, 40, 25)
        self.depth_plus_button = pygame.Rect(BOARD_SIZE + 240, BOARD_SIZE + BOARD_TO_BUTTONS, 40, 25)

    def get_variations(self, opening_name):
        # Filter for a specific opening family
        return self.df[self.df['name'].str.contains(opening_name, case=False)]

    def cycle_mode(self):
        """Cycle to the next available game mode."""
        self.current_mode_index = (self.current_mode_index + 1) % len(MODES)
        current_mode = MODES[self.current_mode_index]

        # Reset board state for the new mode
        self.board = chess.Board()
        self.move_index = 0
        self.puzzle_solved = False
        self.message = f"Switched to {current_mode}"
        self.message_color = HINT_MOVE_COLOR

        # In opening mode, prepare a random line immediately
        if current_mode == MODE_OPENING:
            self.prepare_opening_line()
        return current_mode

    def prepare_opening_line(self):
        """Pick a random variation from the filtered list and set it as the 'solution'."""
        if self.filtered_moves is not None and not self.filtered_moves.empty:
            random_row = self.filtered_moves.sample(n=1).iloc[0]
            uci_moves = random_row['uci'].split()
            # Convert UCI strings to chess.Move objects
            self.solution = [chess.Move.from_uci(m) for m in uci_moves]
            self.game_info = {'white': random_row['name'], 'black': 'Theory'}
            self.message = f"Drill: {random_row['name']}"

    def set_puzzle(self, board, solution, game_info=None):
        """Set a new puzzle."""
        self.board = board.copy()
        self.solution = solution
        self.game_info = game_info or {}
        self.move_index = 0
        self.selected_square = None
        self.dragging_piece = None
        self.legal_moves_from_square = []
        self.message = "Your turn! Find the winning move."
        self.message_color = TEXT_COLOR
        self.puzzle_solved = False
        self.hint_move = None
        self.hint_piece_square = None

    def draw_board(self):
        """Draw the chess board."""
        for rank in range(8):
            for file in range(8):
                x = file * SQUARE_SIZE
                y = rank * SQUARE_SIZE
                color = WHITE if (rank + file) % 2 == 0 else BLACK

                square = chess.square(file, 7 - rank)  # 0-63 for chess lib internally

                # Highlight selected square
                if self.selected_square == square:
                    color = HIGHLIGHT

                # Highlight hint move (expected move when user was wrong)
                if self.hint_move and (square == self.hint_move.from_square or square == self.hint_move.to_square):
                    color = WRONG_MOVE_COLOR  # Orange highlight for wrong move
                
                # Highlight hint piece (when user requests hint)
                if self.hint_piece_square and square == self.hint_piece_square:
                    color = HINT_MOVE_COLOR  # Blue highlight for hint piece

                # Highlight possible moves
                if square in [move.to_square for move in self.legal_moves_from_square]:
                    pygame.draw.rect(self.screen, color, (x, y, SQUARE_SIZE, SQUARE_SIZE))
                    pygame.draw.circle(self.screen, MOVE_HINT, (x + SQUARE_SIZE // 2, y + SQUARE_SIZE // 2), SQUARE_SIZE // 6)
                else:
                    pygame.draw.rect(self.screen, color, (x, y, SQUARE_SIZE, SQUARE_SIZE))

                # Draw piece
                piece = self.board.piece_at(square)
                if piece and (self.dragging_piece is None or self.dragging_piece[0] != square):
                    self.draw_piece(piece, x + SQUARE_SIZE // 2, y + SQUARE_SIZE // 2)

        # Draw dragging piece
        if self.dragging_piece and self.drag_pos:
            piece = self.board.piece_at(self.dragging_piece[0])
            if piece:
                self.draw_piece(piece, self.drag_pos[0], self.drag_pos[1])

        # Draw coordinates (files and ranks)
        self.draw_coordinates()

    def draw_coordinates(self):
        """Draw file letters (a-h) and rank numbers (1-8) on the board."""

        # Draw file letters (a-h) at the bottom
        files = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h']
        for i, file_letter in enumerate(files):
            x = i * SQUARE_SIZE + SQUARE_SIZE - 15
            y = BOARD_SIZE - 15
            self.screen.blit(self.coord_font.render(file_letter, True, COORD_COLOR), (x, y))

        # Draw rank numbers (1-8) on the right side
        for i in range(8):
            rank_number = str(8 - i)
            x = 5
            y = i * SQUARE_SIZE + 5
            self.screen.blit(self.coord_font.render(rank_number, True, COORD_COLOR), (x, y))

    def draw_piece(self, piece, x, y):
        """Draw a chess piece at the given coordinates."""
        piece_image = self.piece_images.get(piece.symbol())
        if piece_image:
            # Center the image at the given coordinates
            rect = piece_image.get_rect(center=(x, y))
            self.screen.blit(piece_image, rect)
        else:
            # Fallback to text if image not found
            symbol = piece.symbol().upper()
            color = (255, 255, 255) if piece.color == chess.WHITE else (0, 0, 0)
            text = self.font_large.render(symbol, True, color)
            self.screen.blit(text, text.get_rect(center=(x, y)))

    def draw_button(self, rect, text, mouse_pos):
        """Draw a button."""
        color = BUTTON_HOVER if rect.collidepoint(mouse_pos) else BUTTON_COLOR
        pygame.draw.rect(self.screen, color, rect, border_radius=5)
        pygame.draw.rect(self.screen, TEXT_COLOR, rect, 2, border_radius=5)

        text_surf = self.font_small.render(text, True, TEXT_COLOR)
        text_rect = text_surf.get_rect(center=rect.center)
        self.screen.blit(text_surf, text_rect)

    def draw_ui(self):
        """Draw the UI elements (info panel, buttons, etc)."""
        mouse_pos = pygame.mouse.get_pos()

        # Info panel background
        info_panel = pygame.Rect(BOARD_SIZE, 0, 300, WINDOW_HEIGHT)
        pygame.draw.rect(self.screen, BG_COLOR, info_panel)

        # Draw Mode Toggle Button
        current_mode_text = f"Mode: {MODES[self.current_mode_index]}"
        self.draw_button(self.mode_button, current_mode_text, mouse_pos)

        # Change title based on mode
        title_text = MODES[self.current_mode_index]
        title = self.font_medium.render(title_text, True, TEXT_COLOR)
        self.screen.blit(title, (BOARD_SIZE + BOARD_TO_BUTTONS, 20))

        # Turn indicator
        if MODES[self.current_mode_index] == MODE_PUZZLE:
            turn_text = "White to move" if self.board.turn == chess.WHITE else "Black to move"
            turn_surf = self.font_small.render(turn_text, True, TEXT_COLOR)
            self.screen.blit(turn_surf, (BOARD_SIZE + BOARD_TO_BUTTONS, 60))

        if MODES[self.current_mode_index] == MODE_OPENING:
            opening_text = self.opening
            opening_surf = self.font_small.render(opening_text, True, TEXT_COLOR)
            self.screen.blit(opening_surf, (BOARD_SIZE + BOARD_TO_BUTTONS, 60))

        # Game information
        y_offset = 90
        if MODES[self.current_mode_index] == MODE_OPENING:
            # Display the number of variations found in the dataset
            line_count = len(self.filtered_moves) if self.filtered_moves is not None else 0
            count_text = self.info_font.render(f"Variations found: {line_count}", True, INFO_COLOR)
            self.screen.blit(count_text, (BOARD_SIZE + BOARD_TO_BUTTONS, y_offset))
            y_offset += 25

            # Display the name of the current line being practiced
            if self.game_info and 'white' in self.game_info:
                line_name = self.game_info['white']
                # Wrap or truncate if the name is too long
                if len(line_name) > 25:
                    line_name = line_name[:22] + "..."
                name_text = self.info_font.render(f"Current: {line_name}", True, TEXT_COLOR)
                self.screen.blit(name_text, (BOARD_SIZE + BOARD_TO_BUTTONS, y_offset))

        elif self.game_info and MODES[self.current_mode_index] == MODE_PUZZLE:

            # Draw players
            white_player = self.game_info.get('white', 'Unknown')
            black_player = self.game_info.get('black', 'Unknown')

            # Truncate long names
            if len(white_player) > 20:
                white_player = white_player[:17] + '...'
            if len(black_player) > 20:
                black_player = black_player[:17] + '...'

            white_text = self.info_font.render(f"White: {white_player}", True, INFO_COLOR)
            self.screen.blit(white_text, (BOARD_SIZE + BOARD_TO_BUTTONS, y_offset))
            y_offset += 20

            black_text = self.info_font.render(f"Black: {black_player}", True, INFO_COLOR)
            self.screen.blit(black_text, (BOARD_SIZE + BOARD_TO_BUTTONS, y_offset))
            y_offset += 25

            # Draw date if available
            date = self.game_info.get('date', '')
            if date and date != 'Unknown':
                date_text = self.info_font.render(f"Date: {date}", True, INFO_COLOR)
                self.screen.blit(date_text, (BOARD_SIZE + BOARD_TO_BUTTONS, y_offset))
                y_offset += 20

            # Draw result
            result = self.game_info.get('result', '*')
            if result != '*':
                result_text = self.info_font.render(f"Result: {result}", True, INFO_COLOR)
                self.screen.blit(result_text, (BOARD_SIZE + BOARD_TO_BUTTONS, y_offset))
                y_offset += 25

        # Buttons
        self.draw_button(self.quit_button, "Quit", mouse_pos)
        if MODES[self.current_mode_index] == MODE_PUZZLE:
            self.draw_button(self.hint_button, "Hint", mouse_pos)
            self.draw_button(self.solution_button, "Show Solution", mouse_pos)
            self.draw_button(self.next_button, "Next Puzzle", mouse_pos)
        # Show 'Next Line' button when in Opening Mode
        if MODES[self.current_mode_index] == MODE_OPENING:
            self.draw_button(self.next_button, "Next Line", mouse_pos)

        # Message area
        msg_y = 550
        if self.message:
            # Word wrap the message
            words = self.message.split()
            lines = []
            current_line = []
            for word in words:
                test_line = ' '.join(current_line + [word])
                if self.font_small.size(test_line)[0] <= 260:
                    current_line.append(word)
                else:
                    if current_line:
                        lines.append(' '.join(current_line))
                    current_line = [word]
            if current_line:
                lines.append(' '.join(current_line))

            for i, line in enumerate(lines):
                msg_surf = self.font_small.render(line, True, self.message_color)
                self.screen.blit(msg_surf, (BOARD_SIZE + BOARD_TO_BUTTONS, msg_y + i * 30))

        # Bottom status bar
        pygame.draw.rect(self.screen, BG_COLOR, pygame.Rect(0, BOARD_SIZE, WINDOW_WIDTH, 100))
        status_text = f"Move {self.move_index + 1} of {len(self.solution)}"
        self.screen.blit(self.font_small.render(status_text, True, TEXT_COLOR), (20, BOARD_SIZE + 40))

        # Draw depth controls
        if MODES[self.current_mode_index] == MODE_PUZZLE:
            self.draw_depth_controls(mouse_pos)

    def draw_depth_controls(self, mouse_pos):
        """Draw puzzle depth controls."""
        # Label
        self.screen.blit(self.depth_label_font.render("Puzzle Depth (moves back):", True, TEXT_COLOR), (BOARD_SIZE + 70, BOARD_SIZE + 5))

        # Minus button
        minus_color = BUTTON_HOVER if self.depth_minus_button.collidepoint(mouse_pos) else BUTTON_COLOR
        pygame.draw.rect(self.screen, minus_color, self.depth_minus_button, border_radius=3)
        minus_text = self.depth_label_font.render("-", True, TEXT_COLOR)
        self.screen.blit(minus_text, minus_text.get_rect(center=self.depth_minus_button.center))

        # Plus button
        plus_color = BUTTON_HOVER if self.depth_plus_button.collidepoint(mouse_pos) else BUTTON_COLOR
        pygame.draw.rect(self.screen, plus_color, self.depth_plus_button, border_radius=3)
        plus_text = self.depth_label_font.render("+", True, TEXT_COLOR)
        self.screen.blit(plus_text, plus_text.get_rect(center=self.depth_plus_button.center))

        # Current depth value
        self.screen.blit(self.depth_label_font.render(str(self.puzzle_depth), True, TEXT_COLOR), (BOARD_SIZE + 140, BOARD_SIZE + 20))

        # Depth range indicator
        self.screen.blit(self.depth_label_font.render(f"({MIN_MOVES}-{MAX_MOVES})", True, (150, 150, 150)),(BOARD_SIZE + 170, BOARD_SIZE + 22))

    def handle_mouse_down(self, pos):
        """Handle mouse button down event."""
        x, y = pos

        # Check button clicks
        if self.hint_button.collidepoint(pos) and MODES[self.current_mode_index] == MODE_PUZZLE:
            self.show_hint()
            return
        elif self.solution_button.collidepoint(pos) and MODES[self.current_mode_index] == MODE_PUZZLE:
            self.show_solution()
            return
        elif self.next_button.collidepoint(pos):
            if MODES[self.current_mode_index] == MODE_OPENING:
                self.board = chess.Board()
                self.move_index = 0
                self.puzzle_solved = False
                self.prepare_opening_line()
                self.hint_move = None
                self.hint_piece_square = None
                return 'refresh'  # Changed from None to 'refresh'
            return 'next'
        elif self.quit_button.collidepoint(pos):
            return 'quit'
        elif self.depth_minus_button.collidepoint(pos) and MODES[self.current_mode_index] == MODE_PUZZLE:
            if self.puzzle_depth > MIN_MOVES:
                self.puzzle_depth -= 1
            return
        elif self.depth_plus_button.collidepoint(pos) and MODES[self.current_mode_index] == MODE_PUZZLE:
            if self.puzzle_depth < MAX_MOVES:
                self.puzzle_depth += 1
            return
        elif self.mode_button.collidepoint(pos):
            new_mode = self.cycle_mode()
            return f'change_to_{new_mode}'  # Return string to main loop to handle data loading

        # Check board clicks
        if x < BOARD_SIZE and y < BOARD_SIZE:
            square = coords_to_square(x, y)
            if square is not None:
                piece = self.board.piece_at(square)
                if piece and piece.color == self.board.turn:
                    self.selected_square = square
                    self.dragging_piece = (square, piece)
                    self.drag_pos = pos
                    self.legal_moves_from_square = [
                        move for move in self.board.legal_moves
                        if move.from_square == square
                    ]

        return None

    def handle_mouse_up(self, pos):
        """Handle mouse button up event."""
        if self.dragging_piece:
            x, y = pos
            to_square = coords_to_square(x, y)
            from_square = self.dragging_piece[0]

            # Only try to make a move if the user dragged to a different square
            if to_square is not None and to_square != from_square:
                move = chess.Move(from_square, to_square)

                # Check for promotion
                piece = self.board.piece_at(from_square)
                if piece and piece.piece_type == chess.PAWN:
                    to_rank = chess.square_rank(to_square)
                    if (piece.color == chess.WHITE and to_rank == 7) or \
                            (piece.color == chess.BLACK and to_rank == 0):
                        move = chess.Move(from_square, to_square, promotion=chess.QUEEN)

                self.try_move(move)

            self.dragging_piece = None
            self.drag_pos = None
            self.selected_square = None
            self.legal_moves_from_square = []

        return None

    def handle_mouse_motion(self, pos):
        """Handle mouse motion event."""
        if self.dragging_piece:
            self.drag_pos = pos

    def try_move(self, move):
        """Try to make a move."""
        if self.puzzle_solved:
            return

        # Check if move is legal
        if move not in self.board.legal_moves:
            self.message = "Illegal move!"
            self.message_color = INCORRECT_COLOR
            return

        # Check if move matches the solution
        expected_move = self.solution[self.move_index]

        if move == expected_move:
            # Clear hints on correct move
            self.hint_move = None
            self.hint_piece_square = None
            # Get SAN notation before pushing the move
            move_san = self.board.san(move)
            self.board.push(move)
            self.move_index += 1
            self.message = f"Correct! {move_san}"
            self.message_color = CORRECT_COLOR

            # Check if puzzle is solved
            if MODES[self.current_mode_index] == MODE_PUZZLE:
                if self.move_index >= len(self.solution):
                    self.message = "PUZZLE SOLVED! Checkmate!"
                    self.message_color = CORRECT_COLOR
                    self.puzzle_solved = True
                elif self.move_index < len(self.solution):
                    # Make opponent's move
                    pygame.time.wait(500)
                    opponent_move = self.solution[self.move_index]
                    opponent_san = self.board.san(opponent_move)
                    self.board.push(opponent_move)
                    self.move_index += 1
                    self.message = f"Opponent plays: {opponent_san}"
                    self.message_color = TEXT_COLOR

                    if self.move_index >= len(self.solution):
                        self.message = "PUZZLE SOLVED! Checkmate!"
                        self.message_color = CORRECT_COLOR
                        self.puzzle_solved = True
            elif MODES[self.current_mode_index] == MODE_OPENING:
                if self.move_index >= len(self.solution):
                    self.message = "OPENING LINE DONE!"
                    self.message_color = CORRECT_COLOR
                    self.puzzle_solved = True
                elif self.move_index < len(self.solution):
                    # Make opponent's move
                    pygame.time.wait(500)
                    opponent_move = self.solution[self.move_index]
                    opponent_san = self.board.san(opponent_move)
                    self.board.push(opponent_move)
                    self.move_index += 1
                    self.message = f"Opponent plays: {opponent_san}"
                    self.message_color = TEXT_COLOR

                    if self.move_index >= len(self.solution):
                        self.message = "OPENING LINE DONE!"
                        self.message_color = CORRECT_COLOR
                        self.puzzle_solved = True
        else:
            # Show hint by highlighting the expected move
            self.hint_move = expected_move
            self.message = f"Incorrect! Try again."
            self.message_color = INCORRECT_COLOR

    def show_hint(self):
        """Show a hint by highlighting the piece that needs to move."""
        if self.move_index < len(self.solution):
            hint_move = self.solution[self.move_index]
            self.hint_piece_square = hint_move.from_square
            piece = self.board.piece_at(hint_move.from_square)
            piece_name = chess.piece_name(piece.piece_type) if piece else "piece"
            self.message = f"Hint: Move the {piece_name}"
            self.message_color = TEXT_COLOR

    def show_solution(self):
        """Visually play through the complete solution on the board."""
        if self.move_index >= len(self.solution):
            self.message = "Puzzle already solved!"
            self.message_color = TEXT_COLOR
            return
        
        # Animate through the solution moves
        for i in range(self.move_index, len(self.solution)):
            move = self.solution[i]
            
            # Highlight the move being shown
            self.hint_move = move
            
            # Get SAN before pushing
            san = self.board.san(move)
            self.board.push(move)
            self.message = f"Solution: {san}"
            
            # Redraw to show the move
            self.screen.fill(BG_COLOR)
            self.draw_board()
            self.draw_ui()
            pygame.display.flip()
            
            # Wait so user can see the move
            pygame.time.wait(1000)
        
        # Mark as solved and show final message
        self.move_index = len(self.solution)
        self.puzzle_solved = True
        self.hint_move = None
        self.message = "Solution shown. Click 'Next Puzzle' to continue."
        self.message_color = TEXT_COLOR

    def run_puzzle(self, board, solution, game_info=None):
        """Run the puzzle GUI."""
        self.set_puzzle(board, solution, game_info)
        clock = pygame.time.Clock()

        running = True
        while running:
            self.screen.fill(BG_COLOR)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return 'quit'
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    result = self.handle_mouse_down(event.pos)
                    if result == 'next':
                        return 'next'
                    elif result == 'quit':
                        return 'quit'
                    elif result == 'refresh':
                        break
                elif event.type == pygame.MOUSEBUTTONUP:
                    self.handle_mouse_up(event.pos)
                elif event.type == pygame.MOUSEMOTION:
                    self.handle_mouse_motion(event.pos)

            self.draw_board()
            self.draw_ui()

            pygame.display.flip()
            clock.tick(60)

        return 'quit'
