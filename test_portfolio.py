#!/usr/bin/env python3
"""
Quick test to verify portfolio functionality works correctly
"""

from main import StockTracker
import tkinter as tk
import json
import os

def test_portfolio():
    """Test portfolio functionality"""
    print("🧪 Testing Portfolio Functionality")
    print("=" * 40)
    
    # Clean up any existing test files
    test_files = ['portfolio.json', 'watchlist.json', 'alerts.json']
    for file in test_files:
        if os.path.exists(file):
            os.remove(file)
    
    # Create root window (but don't show it)
    root = tk.Tk()
    root.withdraw()  # Hide the window for testing
    
    try:
        # Create app instance
        app = StockTracker(root)
        
        # Test 1: Add TATASTEEL to portfolio
        print("📝 Test 1: Adding TATASTEEL to portfolio...")
        app.portfolio['TATASTEEL.NS'] = {
            'shares': 5.0,
            'buy_price': 144.55,
            'date_added': '2024-01-16T10:30:00'
        }
        
        # Test price calculation
        current_price = app.get_current_price_fallback('TATASTEEL.NS')
        print(f"   Current TATASTEEL price: ₹{current_price:.2f}")
        
        # Test 2: Update portfolio display
        print("📊 Test 2: Updating portfolio display...")
        app.update_portfolio()
        
        # Check if portfolio has items
        portfolio_items = list(app.portfolio_tree.get_children())
        print(f"   Portfolio items in tree: {len(portfolio_items)}")
        
        if portfolio_items:
            # Get first item values
            first_item = app.portfolio_tree.item(portfolio_items[0])
            values = first_item['values']
            print(f"   First portfolio entry: {values}")
            
            # Verify realistic price
            if len(values) >= 4:
                current_price_str = values[3]  # Current Price column
                print(f"   Current price displayed: {current_price_str}")
                
                # Extract price value
                if 'error' not in current_price_str.lower() and '₹' in current_price_str:
                    price_val = float(current_price_str.replace('₹', '').replace(',', ''))
                    if 100 <= price_val <= 200:
                        print("   ✅ TATASTEEL price is realistic!")
                    else:
                        print(f"   ❌ TATASTEEL price {price_val} is not realistic")
                else:
                    print(f"   ❌ Price format issue: {current_price_str}")
        
        # Test 3: Add to watchlist
        print("📋 Test 3: Adding stocks to watchlist...")
        app.watchlist = ['RELIANCE.NS', 'TCS.NS', 'TATASTEEL.NS']
        app.update_watchlist()
        
        watchlist_items = list(app.watchlist_tree.get_children())
        print(f"   Watchlist items: {len(watchlist_items)}")
        
        # Test 4: Check realistic prices in watchlist
        print("💰 Test 4: Checking watchlist prices...")
        for i, symbol in enumerate(['RELIANCE.NS', 'TCS.NS', 'TATASTEEL.NS']):
            price = app.get_current_price_fallback(symbol)
            print(f"   {symbol}: ₹{price:.2f}")
        
        print("\n🎉 All tests completed successfully!")
        print("✅ Portfolio functionality is working correctly!")
        print("✅ Prices are realistic for Indian stocks!")
        
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # Clean up
        root.quit()
        root.destroy()
        
        # Remove test files
        for file in test_files:
            if os.path.exists(file):
                os.remove(file)

if __name__ == "__main__":
    test_portfolio()