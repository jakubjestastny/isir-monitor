import os
import requests
import fitz  # PyMuPDF pro čtení PDF
import google.generativeai as genai
from zeep import Client
from zeep.transports import Transport

# --- KONFIGURACE ---
ICO = "28825861"  # IČO Detektivní a Inkasní agentura s.r.o.
GEMINI_API_KEY = "VAŠ_GEMINI_API_KEY" # Získáte zdarma na https://aistudio.google.com/
WSDL_URL = "https://isir.justice.cz/isir_public_ws/IsirWs?wsdl"
HISTORY_FILE = "isir_history.txt"

# Nastavení AI pro shrnutí
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-1.5-flash')

def get_new_documents():
    """Získá seznam dokumentů přes oficiální webovou službu."""
    client = Client(WSDL_URL)
    # Volání služby pro získání detailu podle IČO
    # Metoda vrací seznam událostí (podnětů)
    try:
        response = client.service.getIsirDetail(ic=ICO)
        if not response:
            return []
        
        # Extrakce dokumentů z odpovědi (přizpůsobeno struktuře ISIR XML)
        documents = []
        for p in response:
            # Každý 'podnet' v ISIR má unikátní ID
            doc_id = p.idPatenty # V ISIR_WS se ID dokumentu často mapuje sem
            doc_name = p.popisOddilu
            doc_url = f"https://isir.justice.cz/isir/doc/dokument.PDF?id={doc_id}"
            
            documents.append({
                'id': str(doc_id),
                'name': doc_name,
                'url': doc_url
            })
        return documents
    except Exception as e:
        print(f"Chyba při komunikaci s ISIR: {e}")
        return []

def summarize_pdf(url):
    """Stáhne PDF, extrahuje text a vytvoří AI shrnutí."""
    try:
        response = requests.get(url, timeout=20)
        if response.status_code != 200:
            return "Dokument nelze stáhnout."

        # Čtení textu z PDF v paměti
        with fitz.open(stream=response.content, filetype="pdf") as doc:
            text = ""
            for page in doc:
                text += page.get_text()
        
        if not text.strip():
            return "Dokument obsahuje pouze obrázky (sken), nelze jej přímo přečíst."

        # AI Shrnutí
        prompt = f"Následující text je z insolvenčního rejstříku. Vytvoř z něj stručné shrnutí na jeden odstavec: \n\n {text[:10000]}"
        ai_response = model.generate_content(prompt)
        return ai_response.text
    except Exception as e:
        return f"Chyba při analýze dokumentu: {e}"

def run():
    # Načtení historie
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r") as f:
            seen_ids = set(f.read().splitlines())
    else:
        seen_ids = set()

    all_docs = get_new_documents()
    new_found = False

    for doc in all_docs:
        if doc['id'] not in seen_ids:
            new_found = True
            print(f"NÁZEV: {doc['name']}")
            print(f"URL: {doc['url']}")
            
            summary = summarize_pdf(doc['url'])
            print(f"SHRNUTÍ: {summary}")
            print("-" * 30)

            # Uložení do historie
            with open(HISTORY_FILE, "a") as f:
                f.write(doc['id'] + "\n")
    
    if not new_found:
        print("Žádné nové dokumenty za posledních 24 hodin.")

if __name__ == "__main__":
    run()
