"""MOONDRU - Legends of Vel Nagar.  Run:  python main.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    from game.app import App
    App().run()


if __name__ == "__main__":
    main()
