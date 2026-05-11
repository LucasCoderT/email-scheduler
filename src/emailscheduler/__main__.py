"""Allow `python -m emailscheduler` to launch the daemon."""

from .daemon import main

if __name__ == "__main__":
    main()
