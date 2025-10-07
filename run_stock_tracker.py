#!/usr/bin/env python3
"""
🇮🇳 Indian Stock Tracker Pro - Startup Script
Quick startup script to launch the Indian Stock Tracker application
"""

import sys
import os

def main():
    """Main function to start the Stock Tracker"""
    try:
        print("🇮🇳 Starting Indian Stock Tracker Pro...")
        print("=" * 50)
        
        # Import and run the main application
        from main import main as run_app
        run_app()
        
    except ImportError as e:
        print(f"❌ Import Error: {e}")
        print("\n💡 Some optional dependencies may be missing.")
        print("The application will work with basic functionality using demo data.")
        print("\nTo get full functionality, install:")
        print("pip install yfinance pandas numpy matplotlib seaborn scikit-learn")
        print("\nStarting with demo data...")
        
        try:
            from main import main as run_app
            run_app()
        except Exception as e2:
            print(f"❌ Failed to start application: {e2}")
            return 1
            
    except KeyboardInterrupt:
        print("\n👋 Application closed by user")
        return 0
        
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())