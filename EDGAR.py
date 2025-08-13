"""
Simplified SEC EDGAR Company Lookup for Power Apps
This version is optimized for Power Apps HTTP requests
"""

import json
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global cache to store company data
company_cache = None
cache_timestamp = None
CACHE_DURATION = 24 * 60 * 60 * 1000  # 24 hours in milliseconds


def power_apps_lookup(search_term: str) -> Dict[str, Any]:
    """
    Main function for Power Apps to lookup company information
    
    Args:
        search_term (str): Company name or ticker symbol
        
    Returns:
        Dict[str, Any]: Company information with success status including fiscal year
    """
    try:
        # Validate input
        if not search_term or not isinstance(search_term, str) or search_term.strip() == '':
            return {
                'success': False,
                'companyName': None,
                'ticker': None,
                'cik': None,
                'exchange': None,
                'fiscalYearEnd': None,
                'fiscalYearStartDate': None,
                'error': 'Search term is required'
            }

        # Load company data if needed
        companies = load_company_data()
        if not companies:
            return {
                'success': False,
                'companyName': None,
                'ticker': None,
                'cik': None,
                'exchange': None,
                'fiscalYearEnd': None,
                'fiscalYearStartDate': None,
                'error': 'Failed to load SEC data'
            }

        # Search for companies (now returns all matches)
        found_companies = find_companies(companies, search_term.strip())
        
        if found_companies:
            # If only one company found, return detailed info
            if len(found_companies) == 1:
                company = found_companies[0]
                detailed_info = get_company_details(company['cik'])
                
                return {
                    'success': True,
                    'companyName': company['name'],
                    'ticker': company['ticker'],
                    'cik': company['cik'],
                    'exchange': company['exchange'],
                    'fiscalYearEnd': detailed_info['fiscalYearEnd'],
                    'fiscalYearStartDate': detailed_info['fiscalYearStartDate'],
                    'error': None,
                    'multipleMatches': False
                }
            else:
                # Multiple companies found - return list without detailed info
                return {
                    'success': True,
                    'multipleMatches': True,
                    'companies': found_companies,
                    'count': len(found_companies),
                    'error': None
                }
        else:
            return {
                'success': False,
                'companyName': None,
                'ticker': None,
                'cik': None,
                'exchange': None,
                'fiscalYearEnd': None,
                'fiscalYearStartDate': None,
                'error': f'No company found for: {search_term}'
            }

    except Exception as error:
        logger.error(f"Error in power_apps_lookup: {error}")
        return {
            'success': False,
            'companyName': None,
            'ticker': None,
            'cik': None,
            'exchange': None,
            'fiscalYearEnd': None,
            'fiscalYearStartDate': None,
            'error': str(error)
        }


def load_company_data() -> Optional[List[Dict[str, str]]]:
    """
    Load company data from SEC with caching
    
    Returns:
        Optional[List[Dict[str, str]]]: List of company dictionaries or None if failed
    """
    global company_cache, cache_timestamp
    
    now = datetime.now().timestamp() * 1000  # Convert to milliseconds
    
    # Return cached data if still valid
    if (company_cache and cache_timestamp and 
        (now - cache_timestamp) < CACHE_DURATION):
        return company_cache

    try:
        headers = {
            'User-Agent': 'PowerApps-SEC-Lookup contact@yourcompany.com',  # Update with your contact
            'Accept': 'application/json',
            'Content-Type': 'application/json'
        }
        
        response = requests.get(
            'https://www.sec.gov/files/company_tickers_exchange.json',
            headers=headers,
            timeout=30
        )
        
        response.raise_for_status()
        raw_data = response.json()
        
        # Transform data for easier searching
        companies = []
        if raw_data.get('fields') and raw_data.get('data'):
            cik_index = raw_data['fields'].index('cik')
            name_index = raw_data['fields'].index('name')
            ticker_index = raw_data['fields'].index('ticker')
            exchange_index = raw_data['fields'].index('exchange')

            for row in raw_data['data']:
                companies.append({
                    'cik': str(row[cik_index]).zfill(10),  # Format CIK with leading zeros
                    'name': row[name_index],
                    'ticker': row[ticker_index],
                    'exchange': row[exchange_index]
                })

        # Cache the results
        company_cache = companies
        cache_timestamp = now
        
        return companies

    except Exception as error:
        logger.error(f'Failed to load SEC data: {error}')
        return None


def find_company(companies: List[Dict[str, str]], search_term: str) -> Optional[Dict[str, str]]:
    """
    Find company by ticker or name (returns first match only)
    
    Args:
        companies (List[Dict[str, str]]): List of company dictionaries
        search_term (str): Search term to find company
        
    Returns:
        Optional[Dict[str, str]]: Found company dictionary or None
    """
    found_companies = find_companies(companies, search_term)
    return found_companies[0] if found_companies else None


def find_companies(companies: List[Dict[str, str]], search_term: str) -> List[Dict[str, str]]:
    """
    Find all companies matching the search term
    
    Args:
        companies (List[Dict[str, str]]): List of company dictionaries
        search_term (str): Search term to find companies
        
    Returns:
        List[Dict[str, str]]: List of matching company dictionaries
    """
    normalized_search = search_term.upper().strip()
    found_companies = []
    
    # First try exact ticker match
    for company in companies:
        if (company.get('ticker') and 
            company['ticker'].upper() == normalized_search):
            found_companies.append(company)
    
    # If exact ticker match found, return only those
    if found_companies:
        return found_companies
    
    # Try exact company name match
    for company in companies:
        if (company.get('name') and 
            company['name'].upper() == normalized_search):
            found_companies.append(company)
    
    # If exact name match found, return only those
    if found_companies:
        return found_companies
    
    # Try partial company name match (search term in company name)
    for company in companies:
        if (company.get('name') and 
            normalized_search in company['name'].upper()):
            found_companies.append(company)
    
    # If partial matches found, return those
    if found_companies:
        return found_companies
    
    # Try reverse partial match (company name in search term - for abbreviations)
    for company in companies:
        if (company.get('name') and 
            company['name'].upper() in normalized_search):
            found_companies.append(company)
    
    return found_companies


def get_company_details(cik: str) -> Dict[str, Optional[str]]:
    """
    Get detailed company information including fiscal year from SEC submissions API
    
    Args:
        cik (str): Company CIK number
        
    Returns:
        Dict[str, Optional[str]]: Dictionary with fiscal year information
    """
    try:
        submissions_url = f'https://data.sec.gov/submissions/CIK{cik}.json'
        
        headers = {
            'User-Agent': 'PowerApps-SEC-Lookup contact@yourcompany.com',  # Update with your contact
            'Accept': 'application/json',
            'Content-Type': 'application/json'
        }
        
        response = requests.get(submissions_url, headers=headers, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        
        # Extract fiscal year end (format: MMDD)
        fiscal_year_end = data.get('fiscalYearEnd')
        
        # Calculate fiscal year start date
        fiscal_year_start_date = calculate_fiscal_year_start(fiscal_year_end)

        return {
            'fiscalYearEnd': fiscal_year_end,
            'fiscalYearStartDate': fiscal_year_start_date
        }

    except Exception as error:
        logger.error(f'Failed to get company details: {error}')
        # Return null values if we can't get fiscal year info
        return {
            'fiscalYearEnd': None,
            'fiscalYearStartDate': None
        }


def get_company_by_cik(cik: str) -> Dict[str, Any]:
    """
    Get detailed company information by CIK number
    
    Args:
        cik (str): Company CIK number
        
    Returns:
        Dict[str, Any]: Detailed company information
    """
    try:
        # Load company data
        companies = load_company_data()
        if not companies:
            return {
                'success': False,
                'error': 'Failed to load SEC data'
            }
        
        # Find company by CIK
        company = None
        for comp in companies:
            if comp['cik'] == cik:
                company = comp
                break
        
        if not company:
            return {
                'success': False,
                'error': f'Company with CIK {cik} not found'
            }
        
        # Get detailed information
        detailed_info = get_company_details(cik)
        
        return {
            'success': True,
            'companyName': company['name'],
            'ticker': company['ticker'],
            'cik': company['cik'],
            'exchange': company['exchange'],
            'fiscalYearEnd': detailed_info['fiscalYearEnd'],
            'fiscalYearStartDate': detailed_info['fiscalYearStartDate'],
            'error': None
        }
        
    except Exception as error:
        logger.error(f"Error in get_company_by_cik: {error}")
        return {
            'success': False,
            'error': str(error)
        }


def calculate_fiscal_year_start(fiscal_year_end: Optional[str]) -> Optional[str]:
    """
    Calculate fiscal year start date based on fiscal year end
    
    Args:
        fiscal_year_end (Optional[str]): Fiscal year end in MMDD format (e.g., "0927")
        
    Returns:
        Optional[str]: Fiscal year start date in MMDD format (e.g., "0928")
    """
    if not fiscal_year_end or len(fiscal_year_end) != 4:
        return None

    try:
        month = int(fiscal_year_end[:2])
        day = int(fiscal_year_end[2:])

        # Calculate the day after fiscal year end as fiscal year start
        # Using 2024 as a reference year
        fiscal_end_date = datetime(2024, month, day)
        fiscal_start_date = fiscal_end_date + timedelta(days=1)

        # Format as MMDD
        start_month = f"{fiscal_start_date.month:02d}"
        start_day = f"{fiscal_start_date.day:02d}"

        return start_month + start_day

    except Exception as error:
        logger.error(f'Error calculating fiscal year start: {error}')
        return None


def power_apps_get_suggestions(search_term: str, max_results: int = 10) -> Dict[str, Any]:
    """
    Power Apps Helper: Get multiple suggestions for autocomplete
    
    Args:
        search_term (str): Partial company name or ticker
        max_results (int): Maximum number of results (default: 10)
        
    Returns:
        Dict[str, Any]: Dictionary with suggestions and success status
    """
    try:
        if not search_term or search_term.strip() == '':
            return {
                'success': False,
                'suggestions': [],
                'error': 'Search term is required'
            }

        companies = load_company_data()
        if not companies:
            return {
                'success': False,
                'suggestions': [],
                'error': 'Failed to load SEC data'
            }

        normalized_search = search_term.upper().strip()
        suggestions = []
        
        for company in companies:
            if ((company.get('name') and normalized_search in company['name'].upper()) or
                (company.get('ticker') and normalized_search in company['ticker'].upper())):
                
                suggestions.append({
                    'companyName': company['name'],
                    'ticker': company['ticker'],
                    'cik': company['cik'],
                    'exchange': company['exchange'],
                    'fiscalYearEnd': None,  # Note: Fiscal year data requires additional API call
                    'fiscalYearStartDate': None
                })
                
                if len(suggestions) >= max_results:
                    break

        return {
            'success': True,
            'suggestions': suggestions,
            'error': None
        }

    except Exception as error:
        logger.error(f"Error in power_apps_get_suggestions: {error}")
        return {
            'success': False,
            'suggestions': [],
            'error': str(error)
        }


# Flask/FastAPI integration example
def create_app():
    """
    Example Flask app integration for Power Apps
    """
    try:
        from flask import Flask, request, jsonify
        
        app = Flask(__name__)
        
        @app.route('/lookup', methods=['POST'])
        def lookup_endpoint():
            data = request.get_json()
            search_term = data.get('searchTerm', '')
            result = power_apps_lookup(search_term)
            return jsonify(result)
        
        @app.route('/suggestions', methods=['POST'])
        def suggestions_endpoint():
            data = request.get_json()
            search_term = data.get('searchTerm', '')
            max_results = data.get('maxResults', 10)
            result = power_apps_get_suggestions(search_term, max_results)
            return jsonify(result)
        
        @app.route('/company/<cik>', methods=['GET'])
        def company_details_endpoint(cik):
            result = get_company_by_cik(cik)
            return jsonify(result)
        
        return app
        
    except ImportError:
        logger.warning("Flask not installed. Install with: pip install flask")
        return None


if __name__ == '__main__':
    import sys
    
    if len(sys.argv) > 1:
        # If command line argument provided, search for that company
        search_term = sys.argv[1]
        print(f"Searching for: {search_term}")
        
        # Test lookup
        result = power_apps_lookup(search_term)
        print(f"Lookup Result: {json.dumps(result, indent=2)}")
        
        # Test suggestions
        suggestions = power_apps_get_suggestions(search_term, 3)
        print(f"Suggestions: {json.dumps(suggestions, indent=2)}")
    else:
        # Default test examples
        print("Testing SEC EDGAR Company Lookup...")
        print("Usage: python EDGAR.py 'Company Name or Ticker'")
        print()
        
        # Test lookup
        result = power_apps_lookup("AAPL")
        print(f"AAPL Lookup Result: {json.dumps(result, indent=2)}")
        
        # Test suggestions
        suggestions = power_apps_get_suggestions("Bank", 3)
        print(f"Bank Suggestions: {json.dumps(suggestions, indent=2)}")


"""
POWER APPS INTEGRATION GUIDE:
=============================

1. Deploy this function to a serverless platform (Azure Functions, AWS Lambda, or similar)

2. In Power Apps, use the HTTP connector to call your function:

   For single lookup:
   ────────────────
   ClearCollect(
       CompanyResult,
       With(
           HTTPPost(
               "https://your-function-url/lookup",
               {searchTerm: TextInput1.Text}
           ),
           If(success,
               {
                   Success: true,
                   Company: companyName,
                   Ticker: ticker,
                   CIK: cik,
                   Exchange: exchange,
                   FiscalYearEnd: fiscalYearEnd,
                   FiscalYearStart: fiscalYearStartDate
               },
               {
                   Success: false,
                   Error: error
               }
           )
       )
   );

   For suggestions (autocomplete):
   ─────────────────────────────
   ClearCollect(
       Suggestions,
       HTTPPost(
           "https://your-function-url/suggestions",
           {
               searchTerm: TextInput1.Text,
               maxResults: 10
           }
       ).suggestions
   );

3. Sample Power Apps formula to display results:
   
   Label.Text: If(
       First(CompanyResult).Success,
       "Company: " & First(CompanyResult).Company & 
       " | Ticker: " & First(CompanyResult).Ticker & 
       " | CIK: " & First(CompanyResult).CIK &
       " | Fiscal Year End: " & First(CompanyResult).FiscalYearEnd &
       " | Fiscal Year Start: " & First(CompanyResult).FiscalYearStart,
       "Error: " & First(CompanyResult).Error
   )

4. For real-time search as user types:
   
   Set TextInput1.OnChange property to:
   If(
       Len(TextInput1.Text) > 2,
       ClearCollect(
           Suggestions,
           power_apps_get_suggestions(TextInput1.Text, 5).suggestions
       )
   );

FISCAL YEAR INFORMATION:
═══════════════════════
- fiscalYearEnd: End date in MMDD format (e.g., "0927" = September 27)
- fiscalYearStartDate: Start date in MMDD format (e.g., "0928" = September 28)

The fiscal year start date is calculated as the day after the fiscal year end date.
For companies with fiscal year ending December 31 ("1231"), the start date would be "0101".

EXAMPLE USAGE:
═════════════
power_apps_lookup("AAPL")
→ {
    success: true, 
    companyName: "Apple Inc.", 
    ticker: "AAPL", 
    cik: "0000320193", 
    exchange: "Nasdaq",
    fiscalYearEnd: "0927",
    fiscalYearStartDate: "0928",
    multipleMatches: false
  }

power_apps_lookup("Microsoft")  
→ {
    success: true, 
    companyName: "MICROSOFT CORP", 
    ticker: "MSFT", 
    cik: "0000789019", 
    exchange: "Nasdaq",
    fiscalYearEnd: "0630",
    fiscalYearStartDate: "0701",
    multipleMatches: false
  }

power_apps_lookup("Bank")
→ {
    success: true,
    multipleMatches: true,
    companies: [
      {companyName: "BANK OF AMERICA CORP /DE/", ticker: "BAC", cik: "0000070858", exchange: "NYSE"},
      {companyName: "HDFC BANK LTD", ticker: "HDB", cik: "0001144967", exchange: "NYSE"},
      ...
    ],
    count: 15
  }

get_company_by_cik("0000320193")
→ {
    success: true, 
    companyName: "Apple Inc.", 
    ticker: "AAPL", 
    cik: "0000320193", 
    exchange: "Nasdaq",
    fiscalYearEnd: "0927",
    fiscalYearStartDate: "0928"
  }

power_apps_get_suggestions("Bank", 3)
→ {
    success: true, 
    suggestions: [
      {companyName: "BANK OF AMERICA CORP...", ticker: "BAC", ...}, 
      ...
    ]
  }
"""