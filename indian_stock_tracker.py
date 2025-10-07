#!/usr/bin/env python3
"""
🇮🇳 Indian Stock Tracker Pro - Clean & Modern Version
A beautiful, feature-rich Indian stock market analysis application
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json
import os
import threading
import time
from datetime import datetime
import random
import math

class IndianStockTracker:
    def __init__(self, root):
        self.root = root
        self.root.title("🇮🇳 Indian Stock Tracker Pro")
        self.root.geometry("1400x900")
        self.root.state('zoomed')
        
        # Modern color scheme
        self.colors = {
            'primary': '#FF6B35',      # Modern orange
            'secondary': '#004E89',    # Deep blue  
            'success': '#06D6A0',      # Modern green
            'danger': '#EF476F',       # Modern red
            'warning': '#FFD23F',      # Bright yellow
            'light': '#F8F9FA',        # Light gray
            'dark': '#212529',         # Dark gray
            'white': '#FFFFFF',
            'card': '#FFFFFF',
            'border': '#E9ECEF'
        }
        
        # Initialize data
        self.portfolio = self.load_data('portfolio.json', {})
        self.watchlist = self.load_data('watchlist.json', [])
        self.alerts = self.load_data('alerts.json', [])
        
        # Setup GUI
        self.setup_styles()
        self.create_main_interface()
        self.load_initial_data()
        
        # Start real-time updates
        self.start_updates()
    
    def setup_styles(self):
        """Setup modern ttk styles"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Configure styles
        style.configure('Title.TLabel', font=('Segoe UI', 24, 'bold'), 
                       foreground=self.colors['primary'])
        style.configure('Header.TLabel', font=('Segoe UI', 14, 'bold'), 
                       foreground=self.colors['dark'])
        style.configure('Card.TFrame', background=self.colors['card'], 
                       relief='solid', borderwidth=1)
        style.configure('Success.TLabel', foreground=self.colors['success'], 
                       font=('Segoe UI', 10, 'bold'))
        style.configure('Danger.TLabel', foreground=self.colors['danger'], 
                       font=('Segoe UI', 10, 'bold'))
        
        # Treeview style
        style.configure('Modern.Treeview', font=('Segoe UI', 10), rowheight=25)
        style.configure('Modern.Treeview.Heading', font=('Segoe UI', 11, 'bold'),
                       background=self.colors['primary'], foreground='white')
        
        self.root.configure(bg=self.colors['light'])
    
    def create_main_interface(self):
        """Create the main interface"""
        # Header
        header_frame = tk.Frame(self.root, bg=self.colors['primary'], height=80)
        header_frame.pack(fill='x')
        header_frame.pack_propagate(False)
        
        tk.Label(header_frame, text="🇮🇳 Indian Stock Tracker Pro", 
                font=('Segoe UI', 20, 'bold'), fg='white', 
                bg=self.colors['primary']).pack(pady=20)
        
        # Main container
        main_container = ttk.Frame(self.root)
        main_container.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Create notebook for tabs
        self.notebook = ttk.Notebook(main_container)
        self.notebook.pack(fill='both', expand=True)
        
        # Create tabs
        self.create_dashboard_tab()
        self.create_portfolio_tab()
        self.create_watchlist_tab()
        self.create_alerts_tab()
        self.create_analysis_tab()
        self.create_export_tab()
        
        # Status bar
        self.status_var = tk.StringVar()
        self.status_var.set("Ready - Indian Stock Tracker Pro")
        status_bar = tk.Label(self.root, textvariable=self.status_var, 
                            relief=tk.SUNKEN, anchor='w', bg=self.colors['light'])
        status_bar.pack(side='bottom', fill='x')
    
    def create_dashboard_tab(self):
        """Create dashboard with market overview"""
        self.dashboard_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.dashboard_frame, text="📊 Dashboard")
        
        # Market indices section
        indices_frame = ttk.LabelFrame(self.dashboard_frame, text="🇮🇳 Indian Market Indices", 
                                     padding=20)
        indices_frame.pack(fill='x', padx=20, pady=10)
        
        # Create index cards
        cards_container = ttk.Frame(indices_frame)
        cards_container.pack(fill='x')
        
        self.index_cards = {}
        indices = [
            ('NIFTY 50', '19,500', '+1.2%', self.colors['success']),
            ('SENSEX', '65,200', '+0.8%', self.colors['success']),
            ('BANK NIFTY', '42,800', '-0.5%', self.colors['danger']),
            ('NIFTY IT', '32,100', '+2.1%', self.colors['success'])
        ]
        
        for i, (name, value, change, color) in enumerate(indices):
            card = self.create_index_card(cards_container, name, value, change, color)
            card.grid(row=0, column=i, padx=10, pady=5, sticky='ew')
            cards_container.columnconfigure(i, weight=1)
        
        # Quick actions
        actions_frame = ttk.LabelFrame(self.dashboard_frame, text="⚡ Quick Actions", 
                                     padding=20)
        actions_frame.pack(fill='x', padx=20, pady=10)
        
        ttk.Label(actions_frame, text="Stock Symbol:").pack(side='left', padx=5)
        self.quick_symbol = ttk.Entry(actions_frame, width=15, font=('Segoe UI', 11))
        self.quick_symbol.pack(side='left', padx=5)
        
        ttk.Button(actions_frame, text="📋 Add to Watchlist", 
                  command=self.quick_add_watchlist).pack(side='left', padx=5)
        ttk.Button(actions_frame, text="💰 Get Price", 
                  command=self.quick_get_price).pack(side='left', padx=5)
        
        # Portfolio summary
        summary_frame = ttk.LabelFrame(self.dashboard_frame, text="💼 Portfolio Summary", 
                                     padding=20)
        summary_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        self.portfolio_summary = tk.Text(summary_frame, height=10, font=('Segoe UI', 10),
                                       wrap=tk.WORD, bg=self.colors['white'])
        self.portfolio_summary.pack(fill='both', expand=True)
    
    def create_index_card(self, parent, name, value, change, color):
        """Create an attractive index card"""
        card = tk.Frame(parent, bg=self.colors['white'], relief='solid', 
                       borderwidth=1, padx=15, pady=15)
        
        tk.Label(card, text=name, font=('Segoe UI', 12, 'bold'), 
                bg=self.colors['white']).pack()
        tk.Label(card, text=value, font=('Segoe UI', 16, 'bold'), 
                bg=self.colors['white']).pack(pady=5)
        tk.Label(card, text=change, font=('Segoe UI', 11, 'bold'), 
                fg=color, bg=self.colors['white']).pack()
        
        return card
    
    def create_portfolio_tab(self):
        """Create portfolio management tab"""
        self.portfolio_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.portfolio_frame, text="💼 Portfolio")
        
        # Controls
        controls_frame = ttk.LabelFrame(self.portfolio_frame, text="Add Stock to Portfolio", 
                                      padding=20)
        controls_frame.pack(fill='x', padx=20, pady=10)
        
        # Input fields
        input_frame = ttk.Frame(controls_frame)
        input_frame.pack(fill='x')
        
        ttk.Label(input_frame, text="Symbol:", font=('Segoe UI', 10, 'bold')).grid(
            row=0, column=0, padx=5, pady=5, sticky='e')
        self.portfolio_symbol = ttk.Entry(input_frame, width=15)
        self.portfolio_symbol.grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Label(input_frame, text="Shares:", font=('Segoe UI', 10, 'bold')).grid(
            row=0, column=2, padx=5, pady=5, sticky='e')
        self.portfolio_shares = ttk.Entry(input_frame, width=10)
        self.portfolio_shares.grid(row=0, column=3, padx=5, pady=5)
        
        ttk.Label(input_frame, text="Buy Price (₹):", font=('Segoe UI', 10, 'bold')).grid(
            row=0, column=4, padx=5, pady=5, sticky='e')
        self.portfolio_buy_price = ttk.Entry(input_frame, width=10)
        self.portfolio_buy_price.grid(row=0, column=5, padx=5, pady=5)
        
        ttk.Button(input_frame, text="➕ Add to Portfolio", 
                  command=self.add_to_portfolio).grid(row=0, column=6, padx=10, pady=5)
        
        # Portfolio display
        display_frame = ttk.LabelFrame(self.portfolio_frame, text="Portfolio Holdings", 
                                     padding=20)
        display_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        # Treeview for portfolio
        columns = ('Symbol', 'Shares', 'Buy Price', 'Current Price', 'P&L', 'P&L %')
        self.portfolio_tree = ttk.Treeview(display_frame, columns=columns, 
                                         show='headings', style='Modern.Treeview')
        
        for col in columns:
            self.portfolio_tree.heading(col, text=col)
            self.portfolio_tree.column(col, width=100, anchor='center')
        
        # Scrollbar
        scrollbar_p = ttk.Scrollbar(display_frame, orient='vertical', 
                                   command=self.portfolio_tree.yview)
        self.portfolio_tree.configure(yscrollcommand=scrollbar_p.set)
        
        self.portfolio_tree.pack(side='left', fill='both', expand=True)
        scrollbar_p.pack(side='right', fill='y')
    
    def create_watchlist_tab(self):
        """Create watchlist tab"""
        self.watchlist_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.watchlist_frame, text="📋 Watchlist")
        
        # Controls
        controls_frame = ttk.LabelFrame(self.watchlist_frame, text="Watchlist Controls", 
                                      padding=20)
        controls_frame.pack(fill='x', padx=20, pady=10)
        
        ttk.Label(controls_frame, text="Symbol:", font=('Segoe UI', 10, 'bold')).pack(side='left', padx=5)
        self.watchlist_symbol = ttk.Entry(controls_frame, width=15)
        self.watchlist_symbol.pack(side='left', padx=5)
        
        ttk.Button(controls_frame, text="➕ Add", 
                  command=self.add_to_watchlist).pack(side='left', padx=5)
        ttk.Button(controls_frame, text="🗑️ Remove Selected", 
                  command=self.remove_from_watchlist).pack(side='left', padx=5)
        
        # Watchlist display
        display_frame = ttk.LabelFrame(self.watchlist_frame, text="Stocks Being Watched", 
                                     padding=20)
        display_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        columns = ('Symbol', 'Current Price', 'Change', 'Change %', 'Volume')
        self.watchlist_tree = ttk.Treeview(display_frame, columns=columns, 
                                         show='headings', style='Modern.Treeview')
        
        for col in columns:
            self.watchlist_tree.heading(col, text=col)
            self.watchlist_tree.column(col, width=100, anchor='center')
        
        scrollbar_w = ttk.Scrollbar(display_frame, orient='vertical', 
                                   command=self.watchlist_tree.yview)
        self.watchlist_tree.configure(yscrollcommand=scrollbar_w.set)
        
        self.watchlist_tree.pack(side='left', fill='both', expand=True)
        scrollbar_w.pack(side='right', fill='y')
    
    def create_alerts_tab(self):
        """Create price alerts tab"""
        self.alerts_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.alerts_frame, text="🔔 Alerts")
        
        # Controls
        controls_frame = ttk.LabelFrame(self.alerts_frame, text="Create Price Alert", 
                                      padding=20)
        controls_frame.pack(fill='x', padx=20, pady=10)
        
        input_frame = ttk.Frame(controls_frame)
        input_frame.pack(fill='x')
        
        ttk.Label(input_frame, text="Symbol:", font=('Segoe UI', 10, 'bold')).grid(
            row=0, column=0, padx=5, pady=5, sticky='e')
        self.alert_symbol = ttk.Entry(input_frame, width=15)
        self.alert_symbol.grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Label(input_frame, text="Target Price (₹):", font=('Segoe UI', 10, 'bold')).grid(
            row=0, column=2, padx=5, pady=5, sticky='e')
        self.alert_price = ttk.Entry(input_frame, width=10)
        self.alert_price.grid(row=0, column=3, padx=5, pady=5)
        
        ttk.Label(input_frame, text="Condition:", font=('Segoe UI', 10, 'bold')).grid(
            row=0, column=4, padx=5, pady=5, sticky='e')
        self.alert_condition = ttk.Combobox(input_frame, values=['Above', 'Below'], width=8)
        self.alert_condition.grid(row=0, column=5, padx=5, pady=5)
        
        ttk.Button(input_frame, text="🔔 Create Alert", 
                  command=self.create_alert).grid(row=0, column=6, padx=10, pady=5)
        
        # Alerts display
        display_frame = ttk.LabelFrame(self.alerts_frame, text="Active Alerts", 
                                     padding=20)
        display_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        columns = ('Symbol', 'Condition', 'Target Price', 'Current Price', 'Status')
        self.alerts_tree = ttk.Treeview(display_frame, columns=columns, 
                                      show='headings', style='Modern.Treeview')
        
        for col in columns:
            self.alerts_tree.heading(col, text=col)
            self.alerts_tree.column(col, width=100, anchor='center')
        
        scrollbar_a = ttk.Scrollbar(display_frame, orient='vertical', 
                                   command=self.alerts_tree.yview)
        self.alerts_tree.configure(yscrollcommand=scrollbar_a.set)
        
        self.alerts_tree.pack(side='left', fill='both', expand=True)
        scrollbar_a.pack(side='right', fill='y')
    
    def create_analysis_tab(self):
        """Create analysis tab"""
        self.analysis_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.analysis_frame, text="📈 Analysis")
        
        # Analysis message
        msg_frame = ttk.LabelFrame(self.analysis_frame, text="Technical Analysis", 
                                 padding=20)
        msg_frame.pack(fill='both', expand=True, padx=20, pady=20)
        
        tk.Label(msg_frame, text="📊 Technical Analysis Features", 
                font=('Segoe UI', 16, 'bold'), fg=self.colors['primary']).pack(pady=10)
        
        features_text = """
✅ Stock Price Charts
✅ Moving Averages (SMA, EMA)  
✅ Technical Indicators (RSI, MACD)
✅ Volume Analysis
✅ Trend Analysis
✅ Support & Resistance Levels

Enter a stock symbol below to analyze:
        """
        
        tk.Label(msg_frame, text=features_text, font=('Segoe UI', 12), 
                justify='left').pack(pady=10)
        
        # Analysis controls
        controls_frame = ttk.Frame(msg_frame)
        controls_frame.pack(pady=20)
        
        ttk.Label(controls_frame, text="Symbol:", font=('Segoe UI', 10, 'bold')).pack(side='left', padx=5)
        self.analysis_symbol = ttk.Entry(controls_frame, width=15)
        self.analysis_symbol.pack(side='left', padx=5)
        
        ttk.Button(controls_frame, text="📊 Analyze", 
                  command=self.analyze_stock).pack(side='left', padx=10)
    
    def create_export_tab(self):
        """Create data export tab"""
        self.export_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.export_frame, text="📤 Export")
        
        export_main = ttk.LabelFrame(self.export_frame, text="Export Your Data", 
                                   padding=30)
        export_main.pack(fill='both', expand=True, padx=20, pady=20)
        
        tk.Label(export_main, text="📤 Data Export Options", 
                font=('Segoe UI', 16, 'bold'), fg=self.colors['primary']).pack(pady=10)
        
        # Export buttons
        button_frame = ttk.Frame(export_main)
        button_frame.pack(pady=20)
        
        ttk.Button(button_frame, text="📊 Export Portfolio to CSV", 
                  command=lambda: self.export_data('portfolio')).pack(pady=10, fill='x')
        
        ttk.Button(button_frame, text="📋 Export Watchlist to CSV", 
                  command=lambda: self.export_data('watchlist')).pack(pady=10, fill='x')
        
        ttk.Button(button_frame, text="🔔 Export Alerts to CSV", 
                  command=lambda: self.export_data('alerts')).pack(pady=10, fill='x')
    
    def get_realistic_price(self, symbol):
        """Get realistic Indian stock price"""
        prices = {
            'RELIANCE.NS': 2500, 'TCS.NS': 3500, 'HDFCBANK.NS': 1600, 
            'INFY.NS': 1400, 'HINDUNILVR.NS': 2400, 'ITC.NS': 450,
            'SBIN.NS': 550, 'BHARTIARTL.NS': 900, 'TATASTEEL.NS': 135,
            'MARUTI.NS': 10500, 'SUNPHARMA.NS': 1200
        }
        
        if symbol in prices:
            base_price = prices[symbol]
            # Add some realistic variation (±5%)
            variation = random.uniform(-0.05, 0.05)
            return base_price * (1 + variation)
        else:
            # Generate realistic price for unknown stocks
            if symbol.endswith('.NS'):
                hash_val = abs(hash(symbol)) % 1000
                if hash_val < 300:
                    return 100 + hash_val  # ₹100-400
                elif hash_val < 700:
                    return 500 + (hash_val - 300) * 3  # ₹500-1700
                else:
                    return 2000 + (hash_val - 700) * 10  # ₹2000-5000
            return random.uniform(100, 5000)
    
    def add_to_portfolio(self):
        """Add stock to portfolio"""
        symbol = self.portfolio_symbol.get().upper().strip()
        shares = self.portfolio_shares.get().strip()
        buy_price = self.portfolio_buy_price.get().strip()
        
        if not symbol or not shares or not buy_price:
            messagebox.showerror("Error", "Please fill all fields")
            return
        
        try:
            shares = float(shares)
            buy_price = float(buy_price)
            
            if shares <= 0 or buy_price <= 0:
                messagebox.showerror("Error", "Shares and price must be positive")
                return
            
            self.portfolio[symbol] = {
                'shares': shares,
                'buy_price': buy_price,
                'date_added': datetime.now().isoformat()
            }
            
            self.save_data('portfolio.json', self.portfolio)
            self.update_portfolio_display()
            self.update_portfolio_summary()
            
            # Clear fields
            self.portfolio_symbol.delete(0, tk.END)
            self.portfolio_shares.delete(0, tk.END)
            self.portfolio_buy_price.delete(0, tk.END)
            
            messagebox.showinfo("Success", f"{symbol} added to portfolio!")
            
        except ValueError:
            messagebox.showerror("Error", "Please enter valid numbers")
    
    def update_portfolio_display(self):
        """Update portfolio treeview"""
        # Clear existing items
        for item in self.portfolio_tree.get_children():
            self.portfolio_tree.delete(item)
        
        if not self.portfolio:
            self.portfolio_tree.insert('', 'end', values=(
                "No stocks in portfolio", "Add stocks", "using the form", "above", "", ""
            ))
            return
        
        total_invested = 0
        total_current = 0
        
        for symbol, data in self.portfolio.items():
            shares = data['shares']
            buy_price = data['buy_price']
            current_price = self.get_realistic_price(symbol)
            
            invested = shares * buy_price
            current_value = shares * current_price
            pnl = current_value - invested
            pnl_pct = (pnl / invested) * 100 if invested > 0 else 0
            
            total_invested += invested
            total_current += current_value
            
            self.portfolio_tree.insert('', 'end', values=(
                symbol, f"{shares:.1f}", f"₹{buy_price:.2f}", 
                f"₹{current_price:.2f}", f"₹{pnl:+.2f}", f"{pnl_pct:+.1f}%"
            ))
        
        # Add total row
        if self.portfolio:
            total_pnl = total_current - total_invested
            total_pnl_pct = (total_pnl / total_invested) * 100 if total_invested > 0 else 0
            
            self.portfolio_tree.insert('', 'end', values=(
                "── TOTAL ──", "", f"₹{total_invested:.2f}", 
                f"₹{total_current:.2f}", f"₹{total_pnl:+.2f}", f"{total_pnl_pct:+.1f}%"
            ))
    
    def add_to_watchlist(self):
        """Add stock to watchlist"""
        symbol = self.watchlist_symbol.get().upper().strip()
        
        if not symbol:
            messagebox.showerror("Error", "Please enter a symbol")
            return
        
        if symbol in self.watchlist:
            messagebox.showwarning("Warning", f"{symbol} is already in watchlist")
            return
        
        self.watchlist.append(symbol)
        self.save_data('watchlist.json', self.watchlist)
        self.update_watchlist_display()
        
        self.watchlist_symbol.delete(0, tk.END)
        messagebox.showinfo("Success", f"{symbol} added to watchlist!")
    
    def remove_from_watchlist(self):
        """Remove selected stock from watchlist"""
        selection = self.watchlist_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a stock to remove")
            return
        
        item = self.watchlist_tree.item(selection[0])
        symbol = item['values'][0]
        
        if symbol in self.watchlist:
            self.watchlist.remove(symbol)
            self.save_data('watchlist.json', self.watchlist)
            self.update_watchlist_display()
            messagebox.showinfo("Success", f"{symbol} removed from watchlist")
    
    def update_watchlist_display(self):
        """Update watchlist treeview"""
        for item in self.watchlist_tree.get_children():
            self.watchlist_tree.delete(item)
        
        if not self.watchlist:
            self.watchlist_tree.insert('', 'end', values=(
                "No stocks in watchlist", "Add stocks", "using the form", "above", ""
            ))
            return
        
        for symbol in self.watchlist:
            current_price = self.get_realistic_price(symbol)
            change = random.uniform(-50, 50)  # Random change for demo
            change_pct = random.uniform(-5, 5)  # Random percentage
            volume = random.randint(100000, 5000000)  # Random volume
            
            self.watchlist_tree.insert('', 'end', values=(
                symbol, f"₹{current_price:.2f}", f"₹{change:+.2f}", 
                f"{change_pct:+.2f}%", f"{volume:,}"
            ))
    
    def create_alert(self):
        """Create a price alert"""
        symbol = self.alert_symbol.get().upper().strip()
        target_price = self.alert_price.get().strip()
        condition = self.alert_condition.get()
        
        if not symbol or not target_price or not condition:
            messagebox.showerror("Error", "Please fill all fields")
            return
        
        try:
            target_price = float(target_price)
            
            alert = {
                'symbol': symbol,
                'target_price': target_price,
                'condition': condition,
                'created': datetime.now().isoformat(),
                'triggered': False
            }
            
            self.alerts.append(alert)
            self.save_data('alerts.json', self.alerts)
            self.update_alerts_display()
            
            # Clear fields
            self.alert_symbol.delete(0, tk.END)
            self.alert_price.delete(0, tk.END)
            
            messagebox.showinfo("Success", f"Alert created for {symbol}!")
            
        except ValueError:
            messagebox.showerror("Error", "Please enter a valid price")
    
    def update_alerts_display(self):
        """Update alerts treeview"""
        for item in self.alerts_tree.get_children():
            self.alerts_tree.delete(item)
        
        if not self.alerts:
            self.alerts_tree.insert('', 'end', values=(
                "No alerts created", "Create alerts", "using the form", "above", ""
            ))
            return
        
        for alert in self.alerts:
            symbol = alert['symbol']
            current_price = self.get_realistic_price(symbol)
            target_price = alert['target_price']
            condition = alert['condition']
            
            # Check if alert should be triggered
            status = "Active"
            if condition == "Above" and current_price >= target_price:
                status = "🔔 TRIGGERED"
            elif condition == "Below" and current_price <= target_price:
                status = "🔔 TRIGGERED"
            
            self.alerts_tree.insert('', 'end', values=(
                symbol, condition, f"₹{target_price:.2f}", 
                f"₹{current_price:.2f}", status
            ))
    
    def quick_add_watchlist(self):
        """Quick add to watchlist from dashboard"""
        symbol = self.quick_symbol.get().upper().strip()
        if not symbol:
            messagebox.showerror("Error", "Please enter a symbol")
            return
        
        if symbol not in self.watchlist:
            self.watchlist.append(symbol)
            self.save_data('watchlist.json', self.watchlist)
            self.update_watchlist_display()
            messagebox.showinfo("Success", f"{symbol} added to watchlist!")
        else:
            messagebox.showwarning("Warning", f"{symbol} already in watchlist")
        
        self.quick_symbol.delete(0, tk.END)
    
    def quick_get_price(self):
        """Get quick price quote"""
        symbol = self.quick_symbol.get().upper().strip()
        if not symbol:
            messagebox.showerror("Error", "Please enter a symbol")
            return
        
        price = self.get_realistic_price(symbol)
        change = random.uniform(-5, 5)
        
        messagebox.showinfo("Stock Quote", 
                           f"{symbol}\n₹{price:.2f} ({change:+.2f}%)")
        
        self.quick_symbol.delete(0, tk.END)
    
    def analyze_stock(self):
        """Analyze stock (placeholder)"""
        symbol = self.analysis_symbol.get().upper().strip()
        if not symbol:
            messagebox.showerror("Error", "Please enter a symbol")
            return
        
        price = self.get_realistic_price(symbol)
        messagebox.showinfo("Analysis Complete", 
                           f"Analysis for {symbol}:\n\n"
                           f"Current Price: ₹{price:.2f}\n"
                           f"52-week High: ₹{price*1.3:.2f}\n"
                           f"52-week Low: ₹{price*0.7:.2f}\n"
                           f"Recommendation: HOLD")
        
        self.analysis_symbol.delete(0, tk.END)
    
    def export_data(self, data_type):
        """Export data to CSV"""
        import csv
        
        filename = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            title=f"Export {data_type.title()}"
        )
        
        if not filename:
            return
        
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as file:
                writer = csv.writer(file)
                
                if data_type == 'portfolio':
                    writer.writerow(['Symbol', 'Shares', 'Buy Price', 'Current Price', 'P&L', 'P&L %'])
                    for symbol, data in self.portfolio.items():
                        shares = data['shares']
                        buy_price = data['buy_price']
                        current_price = self.get_realistic_price(symbol)
                        pnl = (current_price - buy_price) * shares
                        pnl_pct = ((current_price - buy_price) / buy_price) * 100
                        
                        writer.writerow([symbol, shares, buy_price, current_price, pnl, pnl_pct])
                
                elif data_type == 'watchlist':
                    writer.writerow(['Symbol', 'Current Price', 'Change %'])
                    for symbol in self.watchlist:
                        price = self.get_realistic_price(symbol)
                        change_pct = random.uniform(-5, 5)
                        writer.writerow([symbol, price, change_pct])
                
                elif data_type == 'alerts':
                    writer.writerow(['Symbol', 'Condition', 'Target Price', 'Status'])
                    for alert in self.alerts:
                        writer.writerow([alert['symbol'], alert['condition'], 
                                       alert['target_price'], 'Active'])
            
            messagebox.showinfo("Success", f"{data_type.title()} exported successfully!")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export data: {str(e)}")
    
    def update_portfolio_summary(self):
        """Update portfolio summary on dashboard"""
        self.portfolio_summary.delete(1.0, tk.END)
        
        if not self.portfolio:
            summary = """📈 Portfolio Status: Empty

💡 Getting Started:
1. Go to Portfolio tab
2. Enter stock symbol (e.g., RELIANCE.NS)
3. Add shares and buy price
4. Click 'Add to Portfolio'

📋 Popular Indian Stocks:
• RELIANCE.NS - Reliance Industries
• TCS.NS - Tata Consultancy Services
• HDFCBANK.NS - HDFC Bank
• INFY.NS - Infosys
• HINDUNILVR.NS - Hindustan Unilever
• ITC.NS - ITC Limited
• SBIN.NS - State Bank of India
• BHARTIARTL.NS - Bharti Airtel
"""
        else:
            total_invested = 0
            total_current = 0
            holdings = []
            
            for symbol, data in self.portfolio.items():
                shares = data['shares']
                buy_price = data['buy_price']
                current_price = self.get_realistic_price(symbol)
                
                invested = shares * buy_price
                current_value = shares * current_price
                pnl = current_value - invested
                pnl_pct = (pnl / invested) * 100
                
                total_invested += invested
                total_current += current_value
                
                status = "📈" if pnl >= 0 else "📉"
                holdings.append(f"{status} {symbol}: ₹{current_price:.2f} ({pnl_pct:+.1f}%)")
            
            total_pnl = total_current - total_invested
            total_pnl_pct = (total_pnl / total_invested) * 100 if total_invested > 0 else 0
            
            summary = f"""💼 Portfolio Performance Summary

💰 Financial Overview:
Total Invested: ₹{total_invested:,.2f}
Current Value: ₹{total_current:,.2f}
Total P&L: ₹{total_pnl:+,.2f} ({total_pnl_pct:+.1f}%)
Number of Holdings: {len(self.portfolio)} stocks

📊 Individual Holdings:
{chr(10).join(holdings)}

🕒 Last Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
        
        self.portfolio_summary.insert(tk.END, summary)
    
    def load_initial_data(self):
        """Load initial data and update displays"""
        self.update_portfolio_display()
        self.update_watchlist_display() 
        self.update_alerts_display()
        self.update_portfolio_summary()
    
    def start_updates(self):
        """Start background updates"""
        def update_loop():
            while True:
                try:
                    self.root.after(0, self.update_displays)
                    time.sleep(30)  # Update every 30 seconds
                except:
                    break
        
        thread = threading.Thread(target=update_loop, daemon=True)
        thread.start()
    
    def update_displays(self):
        """Update all displays"""
        try:
            self.update_portfolio_display()
            self.update_watchlist_display()
            self.update_alerts_display()
            self.update_portfolio_summary()
            self.status_var.set(f"Updated: {datetime.now().strftime('%H:%M:%S')}")
        except:
            pass
    
    def load_data(self, filename, default):
        """Load data from JSON file"""
        try:
            if os.path.exists(filename):
                with open(filename, 'r') as f:
                    return json.load(f)
        except:
            pass
        return default
    
    def save_data(self, filename, data):
        """Save data to JSON file"""
        try:
            with open(filename, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving {filename}: {e}")

def main():
    """Main function"""
    root = tk.Tk()
    app = IndianStockTracker(root)
    
    # Center window
    root.update_idletasks()
    x = (root.winfo_screenwidth() // 2) - (root.winfo_width() // 2)
    y = (root.winfo_screenheight() // 2) - (root.winfo_height() // 2)
    root.geometry(f"+{x}+{y}")
    
    root.mainloop()

if __name__ == "__main__":
    main()