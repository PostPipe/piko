import json

def scrub_auth():
    try:
        with open('auth-presets.json', 'r') as f:
            data = json.load(f)
        
        for preset in data.get('presets', []):
            if 'providers' in preset:
                if 'smtpPass' in preset['providers']:
                    preset['providers']['smtpPass'] = '${SMTP_PASS}'
                if 'smtpUser' in preset['providers']:
                    preset['providers']['smtpUser'] = '${SMTP_USER}'
                if 'smtpHost' in preset['providers']:
                    preset['providers']['smtpHost'] = '${SMTP_HOST}'
            if 'connectorId' in preset:
                preset['connectorId'] = '${CONNECTOR_ID}'

        with open('auth-presets.json', 'w') as f:
            json.dump(data, f, indent=4)
        print("Scrubbed auth-presets.json")
    except Exception as e:
        print(f"Error scrubbing auth-presets: {e}")

def scrub_forms():
    try:
        with open('forms-.json', 'r') as f:
            data = json.load(f)
        
        for form in data.get('forms', []):
            if 'connectorId' in form:
                form['connectorId'] = '${CONNECTOR_ID}'
            if 'targetDatabase' in form:
                form['targetDatabase'] = '${TARGET_DATABASE}'
                
        with open('forms-.json', 'w') as f:
            json.dump(data, f, indent=4)
        print("Scrubbed forms-.json")
    except Exception as e:
        print(f"Error scrubbing forms: {e}")

if __name__ == "__main__":
    scrub_auth()
    scrub_forms()
