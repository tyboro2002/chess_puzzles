import requests
import chess
import chess.pgn
import io
import random
from datetime import datetime
import pygame
from chess_gui import ChessGUI


class ChessPuzzleGenerator:
    """Downloads games from chess.com and generates puzzles from checkmate positions."""

    def __init__(self):
        self.base_url = "https://api.chess.com/pub"
        self.headers = {"User-Agent": "ChessPuzzleGenerator/1.0"}

    def get_player_games(self, username, year, month):
        """Download all games for a player in a specific month."""
        url = f"{self.base_url}/player/{username}/games/{year}/{month:02d}"
        try:
            response = requests.get(url, headers=self.headers)
            response.raise_for_status()
            return response.json().get('games', [])
        except Exception as e:
            print(f"Error downloading games for {username}: {e}")
            return []

    def download_grandmaster_games(self, usernames, num_months=3):
        """Download recent games from multiple grandmasters."""
        all_games = []
        current_date = datetime.now()

        for username in usernames:
            print(f"Downloading games from {username}...")
            for i in range(num_months+1):
                year = current_date.year
                month = current_date.month - i

                # Adjust year if month goes negative
                while month <= 0:
                    month += 12
                    year -= 1

                games = self.get_player_games(username, year, month)
                all_games.extend(games)
                print(f"  Found {len(games)} games from {year}-{month:02d}")

        print(f"\nTotal games downloaded: {len(all_games)}")
        return all_games

    @staticmethod
    def parse_pgn_from_game(game_data):
        """Parse a PGN string and return a chess.pgn.Game object."""
        pgn_text = game_data.get('pgn', '')
        if not pgn_text:
            return None

        try:
            pgn = io.StringIO(pgn_text)
            return chess.pgn.read_game(pgn)
        except Exception:
            return None

    @staticmethod
    def is_checkmate_game(game):
        """Check if a game ended in checkmate."""
        if game is None:
            return False

        board = game.board()
        for move in game.mainline_moves():
            board.push(move)

        return board.is_checkmate()

    def filter_checkmate_games(self, games):
        """Filter only games that ended in checkmate."""
        checkmate_games = []

        print("\nFiltering for checkmate games...")
        for game_data in games:
            game = self.parse_pgn_from_game(game_data)
            if game and self.is_checkmate_game(game):
                checkmate_games.append(game)

        print(f"Found {len(checkmate_games)} games ending in checkmate")
        return checkmate_games

    @staticmethod
    def create_puzzle(game, moves_back=4):
        """Create a puzzle by going back N moves from the end.
        
        Args:
            game: A chess.pgn.Game object
            moves_back: Number of moves to go back from checkmate
            
        Returns:
            Tuple of (board, solution, all_moves, game_info) or (None, None, None, None)
        """
        board = game.board()
        moves = list(game.mainline_moves())

        if len(moves) < moves_back + 1:
            return None, None, None, None

        # Find which side won (delivered checkmate)
        final_board = game.board()
        for move in moves:
            final_board.push(move)
        
        winning_side = not final_board.turn
        
        # Replay all moves except the last N
        puzzle_moves = moves[:-moves_back]
        for move in puzzle_moves:
            board.push(move)
        
        # Ensure it's the winning side's turn
        if board.turn != winning_side:
            if len(moves) < moves_back + 2:
                return None, None, None, None
            board = game.board()
            puzzle_moves = moves[:-(moves_back + 1)]
            for move in puzzle_moves:
                board.push(move)
            moves_back += 1

        solution = moves[-moves_back:]
        
        # Extract game metadata
        game_info = {
            'white': game.headers.get('White', 'Unknown'),
            'black': game.headers.get('Black', 'Unknown'),
            'date': game.headers.get('Date', 'Unknown'),
            'event': game.headers.get('Event', 'Unknown'),
            'result': game.headers.get('Result', '*'),
            'time_control': game.headers.get('TimeControl', 'Unknown'),
        }

        return board.copy(), solution, moves, game_info


def main():
    """Main function to run the chess puzzle generator."""
    generator = ChessPuzzleGenerator()
    gui = ChessGUI()

    # List of top grandmasters from chess.com
    grandmasters = [
        # 'magnuscarlsen',
        # 'hikaru',
        # 'fabianocaruana',
        'tyboverslype'
    ]

    print("Chess Puzzle Generator")
    print("=" * 40)
    print("Downloading games from top grandmasters...")

    # Download and filter games
    games = generator.download_grandmaster_games(grandmasters, num_months=4)
    if not games:
        print("No games downloaded. Please check your internet connection.")
        return

    checkmate_games = generator.filter_checkmate_games(games)
    if not checkmate_games:
        print("No checkmate games found. Try downloading more months of games.")
        return

    print(f"\nGenerating puzzles from {len(checkmate_games)} checkmate games...")
    print("Starting GUI...")

    # Main puzzle loop
    while True:
        game = random.choice(checkmate_games)
        board, solution, all_moves, game_info = generator.create_puzzle(game, gui.puzzle_depth)

        if board is None:
            continue

        print("\n" + "=" * 40)
        print("NEW PUZZLE")
        print("=" * 40)
        print(f"From a game with {len(all_moves)} moves")
        print(f"Puzzle: Find checkmate in {len(solution)} moves")
        print(f"Depth: {gui.puzzle_depth} moves back from checkmate")

        result = gui.run_puzzle(board, solution, game_info)
        
        if result == 'quit':
            break

    pygame.quit()
    print("\nThank you for playing!")


if __name__ == "__main__":
    main()
