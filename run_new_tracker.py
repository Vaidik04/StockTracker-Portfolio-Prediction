#!/usr/bin/env python3
"""
Launcher script for the new Indian Stock Tracker Pro
"""

try:
    print("🇮🇳 Starting Indian Stock Tracker Pro...")
    from indian_stock_tracker import main
    main()
except ImportError as e:
    print(f"❌ Import Error: {e}")
    print("Make sure you're running this from the correct directory")
except Exception as e:
    print(f"❌ Error: {e}")
    input("Press Enter to exit...")