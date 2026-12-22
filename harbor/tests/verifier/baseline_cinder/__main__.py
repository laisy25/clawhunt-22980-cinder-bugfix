"""Allow ``python -m cinder script.cinder``."""

from .cli import main

raise SystemExit(main())
