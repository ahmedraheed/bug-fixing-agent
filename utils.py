# Utility functions

def calculate_discount(price, discount_percent):
    """
    Calculate final price after discount.
    Example: 100 price with 20% discount should be 80.
    """
    # BUG: Multiplying price with discount_percent instead of subtracting!
    return price * (discount_percent / 100)

def is_even(number):
    return number % 2 == 0