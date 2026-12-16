<!-- Excerpt of https://developers.openai.com/api/docs/pricing fetched 2026-12-16, kept only for parser tests. -->
    

Flagship models


    


Use **Short** for up to 272,000 input tokens. Above that, use **Long** where available. For [GPT‑6.3 Astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra), Long rates apply to the entire request.

    


  

  
Speed

  

    Prices per 1M tokens.

  

Standard


      
### Standard pricing data

| Model | Short context input | Short context output | Short context cached input | Short context 30m write | Short context 12h write | Long context input | Long context output | Long context cached input | Long context 30m write | Long context 12h write |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gpt-6.3-astra | $8.00 | $40.00 | $0.40 | $10.00 | $20.00 | $16.00 | $60.00 | $0.80 | $20.00 | $40.00 |
| gpt-6.2-sol | $2.00 | $10.00 | $0.10 | $2.50 | $5.00 | $4.00 | $15.00 | $0.20 | $5.00 | $10.00 |
| gpt-6.1-terra | $1.00 | $5.00 | $0.05 | $1.25 | $2.50 | $2.00 | $7.50 | $0.10 | $2.50 | $5.00 |
| gpt-6-luna | $0.10 | $0.50 | $0.01 | $0.125 | $0.25 | $0.20 | $0.75 | $0.02 | $0.25 | $0.50 |
| gpt-6.2-astra | $8.00 | $40.00 | $0.40 | $10.00 | $20.00 | $16.00 | $60.00 | $0.80 | $20.00 | $40.00 |
| gpt-6-astra | $10.00 | $50.00 | $1.00 | $12.50 | $25.00 | $20.00 | $75.00 | $2.00 | $25.00 | $50.00 |
| gpt-6.1-sol | $2.00 | $10.00 | $0.10 | $2.50 | $5.00 | $4.00 | $15.00 | $0.20 | $5.00 | $10.00 |
| gpt-6-sol | $2.00 | $10.00 | $0.20 | $2.50 | $5.00 | $4.00 | $15.00 | $0.40 | $5.00 | $10.00 |
| gpt-5.6-sol | $5.00 | $30.00 | $0.50 | $6.25 | $12.50 | $10.00 | $45.00 | $1.00 | $12.50 | $25.00 |
| gpt-5.6-terra | $2.00 | $12.00 | $0.20 | $2.50 | $5.00 | $4.00 | $18.00 | $0.40 | $5.00 | $10.00 |
| gpt-5.6-luna | $0.20 | $1.20 | $0.02 | $0.25 | $0.50 | $0.40 | $1.80 | $0.04 | $0.50 | $1.00 |
| gpt-5.5 (<272K context length) | $5.00 | $30.00 | $0.50 | - | - | $10.00 | $45.00 | $1.00 | - | - |
| gpt-5.5-pro (<272K context length) | $30.00 | $180.00 | - | - | - | $60.00 | $270.00 | - | - | - |
| gpt-5.4 (<272K context length) | $2.50 | $15.00 | $0.25 | - | - | $5.00 | $22.50 | $0.50 | - | - |
| gpt-5.4-pro (<272K context length) | $30.00 | $180.00 | - | - | - | $60.00 | $270.00 | - | - | - |

| Model | Input | Output | Cached input |
| --- | --- | --- | --- |
| gpt-5.4-mini | $0.75 | $4.50 | $0.075 |
| gpt-5.4-nano | $0.20 | $1.25 | $0.02 |
| gpt-5.2 | $1.75 | $14.00 | $0.175 |
| gpt-5.2-pro | $21.00 | $168.00 | - |
| gpt-5.1 | $1.25 | $10.00 | $0.125 |
| gpt-4.1 | $2.00 | $8.00 | $0.50 |
| gpt-4.1-mini | $0.40 | $1.60 | $0.10 |
| gpt-4o | $2.50 | $10.00 | $1.25 |
| gpt-4o-mini | $0.15 | $0.60 | $0.075 |


<a id="background-completion-windows"></a>
      


For GPT‑6.3 Astra, GPT‑6.2 Astra, GPT‑6.2 Sol, GPT‑6.1 Terra, and GPT‑6 Luna, model token rates for [eligible background requests](https://developers.openai.com/api/docs/guides/background.md#use-discounted-completion-windows) are 30% below Standard for the 2‑hour completion window and 40% below Standard for the 8‑hour completion window.

      

    

    

      
Fast


      
### Fast pricing data

| Model | Short context input | Short context output | Short context cached input | Short context 30m write | Short context 12h write | Long context input | Long context output | Long context cached input | Long context 30m write | Long context 12h write |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gpt-6.3-astra | $16.00 | $80.00 | $0.80 | $20.00 | $40.00 | $32.00 | $120.00 | $1.60 | $40.00 | $80.00 |
| gpt-6.2-sol | $4.00 | $20.00 | $0.20 | $5.00 | $10.00 | $8.00 | $30.00 | $0.40 | $10.00 | $20.00 |
| gpt-6.1-terra | $2.00 | $10.00 | $0.10 | $2.50 | $5.00 | $4.00 | $15.00 | $0.20 | $5.00 | $10.00 |
| gpt-6-luna | $0.20 | $1.00 | $0.02 | $0.25 | $0.50 | $0.40 | $1.50 | $0.04 | $0.50 | $1.00 |
| gpt-6.2-astra | $16.00 | $80.00 | $0.80 | $20.00 | $40.00 | $32.00 | $120.00 | $1.60 | $40.00 | $80.00 |
| gpt-6-astra | $20.00 | $100.00 | $2.00 | $25.00 | $50.00 | $40.00 | $150.00 | $4.00 | $50.00 | $100.00 |
| gpt-6.1-sol | $4.00 | $20.00 | $0.20 | $5.00 | $10.00 | $8.00 | $30.00 | $0.40 | $10.00 | $20.00 |
| gpt-6-sol | $4.00 | $20.00 | $0.40 | $5.00 | $10.00 | $8.00 | $30.00 | $0.80 | $10.00 | $20.00 |
| gpt-5.6-sol | $10.00 | $60.00 | $1.00 | $12.50 | $25.00 | $20.00 | $90.00 | $2.00 | $25.00 | $50.00 |
| gpt-5.6-terra | $4.00 | $24.00 | $0.40 | $5.00 | $10.00 | $8.00 | $36.00 | $0.80 | $10.00 | $20.00 |
| gpt-5.6-luna | $0.40 | $2.40 | $0.04 | $0.50 | $1.00 | $0.80 | $3.60 | $0.08 | $1.00 | $2.00 |
| gpt-5.5 (<272K context length) | $12.50 | $75.00 | $1.25 | - | - | - | - | - | - | - |
| gpt-5.4 (<272K context length) | $5.00 | $30.00 | $0.50 | - | - | - | - | - | - | - |

| Model | Input | Output | Cached input |
| --- | --- | --- | --- |
| gpt-5.4-mini | $1.50 | $9.00 | $0.15 |
| gpt-5.2 | $3.50 | $28.00 | $0.35 |
| gpt-5.1 | $2.50 | $20.00 | $0.25 |
| gpt-4.1 | $3.50 | $14.00 | $0.875 |
| gpt-4.1-mini | $0.70 | $2.80 | $0.175 |
| gpt-4o | $4.25 | $17.00 | $2.125 |
| gpt-4o-mini | $0.25 | $1.00 | $0.125 |

      


Priority processing was renamed Fast mode on July 30, 2026.

      

    

    

      
Ultrafast

      
### Ultrafast pricing data

| Model | Short context input | Short context output | Short context cached input | Short context 30m write | Short context 12h write | Long context input | Long context output | Long context cached input | Long context 30m write | Long context 12h write |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gpt-6.2-astra | $24.00 | $120.00 | $1.20 | $30.00 | $60.00 | $48.00 | $180.00 | $2.40 | $60.00 | $120.00 |
| gpt-6.2-sol | $6.00 | $30.00 | $0.30 | $7.50 | $15.00 | $12.00 | $45.00 | $0.60 | $15.00 | $30.00 |
| gpt-6-astra | $60.00 | $300.00 | $6.00 | $75.00 | $150.00 | $120.00 | $450.00 | $12.00 | $150.00 | $300.00 |
| gpt-6.1-sol | $12.00 | $60.00 | $0.60 | $15.00 | $30.00 | $24.00 | $90.00 | $1.20 | $30.00 | $60.00 |


      


Promotional Ultrafast pricing for GPT-6.2 Astra and Sol ends February 28, 2027 (Pacific time). Starting March 1, Ultrafast costs 6× the Standard rate for these models.

      

    

    

      
Batch

      


For GPT‑6.3 Astra, GPT‑6.2 Astra, and GPT‑6.2 Sol, these rates apply only to the Batch API. These models don’t support Flex processing.

      


      
### Batch pricing data

#### Batch

| Model | Short context input | Short context output | Short context cached input | Short context 30m write | Short context 12h write | Long context input | Long context output | Long context cached input | Long context 30m write | Long context 12h write |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gpt-6.3-astra | $4.00 | $20.00 | $0.20 | $5.00 | $10.00 | $8.00 | $30.00 | $0.40 | $10.00 | $20.00 |
| gpt-6.2-sol | $1.00 | $5.00 | $0.05 | $1.25 | $2.50 | $2.00 | $7.50 | $0.10 | $2.50 | $5.00 |
| gpt-6.1-terra | $0.50 | $2.50 | $0.025 | $0.625 | $1.25 | $1.00 | $3.75 | $0.05 | $1.25 | $2.50 |
| gpt-6-luna | $0.05 | $0.25 | $0.005 | $0.0625 | $0.125 | $0.10 | $0.375 | $0.01 | $0.125 | $0.25 |
| gpt-6.2-astra | $4.00 | $20.00 | $0.20 | $5.00 | $10.00 | $8.00 | $30.00 | $0.40 | $10.00 | $20.00 |
| gpt-6-astra | $5.00 | $25.00 | $0.50 | $6.25 | $12.50 | $10.00 | $37.50 | $1.00 | $12.50 | $25.00 |
| gpt-6.1-sol | $1.00 | $5.00 | $0.05 | $1.25 | $2.50 | $2.00 | $7.50 | $0.10 | $2.50 | $5.00 |
| gpt-6-sol | $1.00 | $5.00 | $0.10 | $1.25 | $2.50 | $2.00 | $7.50 | $0.20 | $2.50 | $5.00 |
| gpt-5.6-sol | $2.50 | $15.00 | $0.25 | $3.125 | $6.25 | $5.00 | $22.50 | $0.50 | $6.25 | $12.50 |
| gpt-5.6-terra | $1.00 | $6.00 | $0.10 | $1.25 | $2.50 | $2.00 | $9.00 | $0.20 | $2.50 | $5.00 |
| gpt-5.6-luna | $0.10 | $0.60 | $0.01 | $0.125 | $0.25 | $0.20 | $0.90 | $0.02 | $0.25 | $0.50 |
| gpt-5.5 (<272K context length) | $2.50 | $15.00 | $0.25 | - | - | $5.00 | $22.50 | $0.50 | - | - |
| gpt-5.5-pro (<272K context length) | $15.00 | $90.00 | - | - | - | - | - | - | - | - |
| gpt-5.4 (<272K context length) | $1.25 | $7.50 | $0.13 | - | - | $2.50 | $11.25 | $0.25 | - | - |
| gpt-5.4-pro (<272K context length) | $15.00 | $90.00 | - | - | - | $30.00 | $135.00 | - | - | - |

| Model | Input | Output | Cached input |
| --- | --- | --- | --- |
| gpt-5.4-mini | $0.375 | $2.25 | $0.0375 |
| gpt-5.4-nano | $0.10 | $0.625 | $0.01 |
| gpt-5.2 | $0.875 | $7.00 | $0.0875 |
| gpt-5.2-pro | $10.50 | $84.00 | - |
| gpt-5.1 | $0.625 | $5.00 | $0.0625 |
| gpt-4.1 | $1.00 | $4.00 | - |
| gpt-4.1-mini | $0.20 | $0.80 | - |
| gpt-4o | $1.25 | $5.00 | - |
| gpt-4o-mini | $0.075 | $0.30 | - |

#### Flex

| Model | Short context input | Short context output | Short context cached input | Short context 30m write | Short context 12h write | Long context input | Long context output | Long context cached input | Long context 30m write | Long context 12h write |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gpt-6-astra | $5.00 | $25.00 | $0.50 | $6.25 | $12.50 | $10.00 | $37.50 | $1.00 | $12.50 | $25.00 |
| gpt-6.1-sol | $1.00 | $5.00 | $0.05 | $1.25 | $2.50 | $2.00 | $7.50 | $0.10 | $2.50 | $5.00 |
| gpt-6.1-terra | $0.50 | $2.50 | $0.025 | $0.625 | $1.25 | $1.00 | $3.75 | $0.05 | $1.25 | $2.50 |
| gpt-6-luna | $0.05 | $0.25 | $0.005 | $0.0625 | $0.125 | $0.10 | $0.375 | $0.01 | $0.125 | $0.25 |
| gpt-6-sol | $1.00 | $5.00 | $0.10 | $1.25 | $2.50 | $2.00 | $7.50 | $0.20 | $2.50 | $5.00 |
| gpt-5.6-sol | $2.50 | $15.00 | $0.25 | $3.125 | $6.25 | $5.00 | $22.50 | $0.50 | $6.25 | $12.50 |
| gpt-5.6-terra | $1.00 | $6.00 | $0.10 | $1.25 | $2.50 | $2.00 | $9.00 | $0.20 | $2.50 | $5.00 |
| gpt-5.6-luna | $0.10 | $0.60 | $0.01 | $0.125 | $0.25 | $0.20 | $0.90 | $0.02 | $0.25 | $0.50 |
| gpt-5.5 (<272K context length) | $2.50 | $15.00 | $0.25 | - | - | $5.00 | $22.50 | $0.50 | - | - |
| gpt-5.5-pro (<272K context length) | $15.00 | $90.00 | - | - | - | - | - | - | - | - |
| gpt-5.4 (<272K context length) | $1.25 | $7.50 | $0.13 | - | - | $2.50 | $11.25 | $0.25 | - | - |
| gpt-5.4-pro (<272K context length) | $15.00 | $90.00 | - | - | - | $30.00 | $135.00 | - | - | - |

| Model | Input | Output | Cached input |
| --- | --- | --- | --- |
| gpt-5.4-mini | $0.375 | $2.25 | $0.0375 |
| gpt-5.4-nano | $0.10 | $0.625 | $0.01 |
| gpt-5.2 | $0.875 | $7.00 | $0.0875 |
| gpt-5.1 | $0.625 | $5.00 | $0.0625 |


  


Regional processing (data residency) adds 10% for models released on or after March 5, 2026. FedRAMP adds 10%. For GPT‑6.3 Astra, the total premium is 10% when both apply. [Private Inference](https://openai.com/business/private-intelligence/) (alpha) adds 40% to standard token rates and uses confidential computing to help protect prompts and responses during processing.

  







<a id="image-tokens"></a>

Multimodal models

    

Specialized models


  

  
Speed

  

    Prices per 1M tokens.


  

Standard


      
### Grouped Pricing Table data

| Category | Model | Input | Output | Cached input | 30m write | 12h write |
| --- | --- | --- | --- | --- | --- | --- |
| <a id="cyber-models"></a>Cyber — Trusted Access: [Daybreak](https://openai.com/daybreak/) | gpt-6-cyber (short context) | $20.00 | $100.00 | $2.00 | $25.00 | $50.00 |
| Cyber — Trusted Access: [Daybreak](https://openai.com/daybreak/) | gpt-6-cyber (long context) | $40.00 | $150.00 | $4.00 | $50.00 | $100.00 |
| Cyber — Trusted Access: [Daybreak](https://openai.com/daybreak/) | gpt-5.6-cyber (short context) | $12.50 | $75.00 | $1.25 | $15.625 | $31.25 |
| Cyber — Trusted Access: [Daybreak](https://openai.com/daybreak/) | gpt-5.6-cyber (long context) | - | - | - | - | - |
| Cyber — Trusted Access: [Daybreak](https://openai.com/daybreak/) | gpt-5.5-cyber-preview (short context) | $12.50 | $75.00 | $1.25 | - | - |
| Cyber — Trusted Access: [Daybreak](https://openai.com/daybreak/) | gpt-5.5-cyber-preview (long context) | - | - | - | - | - |
| <a id="life-sciences-models"></a>Life Sciences — Trusted Access: [Rosalind](https://help.openai.com/en/articles/20001193-gpt-rosalind-for-life-sciences-research) | gpt-6-rosalind (short context) | $10.00 | $50.00 | $1.00 | $12.50 | $25.00 |
| Life Sciences — Trusted Access: [Rosalind](https://help.openai.com/en/articles/20001193-gpt-rosalind-for-life-sciences-research) | gpt-6-rosalind (long context) | $20.00 | $75.00 | $2.00 | $25.00 | $50.00 |
| Life Sciences — Trusted Access: [Rosalind](https://help.openai.com/en/articles/20001193-gpt-rosalind-for-life-sciences-research) | gpt-rosalind-research (short context) | $5.00 | $25.00 | $0.50 | - | - |
| Life Sciences — Trusted Access: [Rosalind](https://help.openai.com/en/articles/20001193-gpt-rosalind-for-life-sciences-research) | gpt-rosalind-research (long context) | - | - | - | - | - |
| Life Sciences — Trusted Access: [Rosalind](https://help.openai.com/en/articles/20001193-gpt-rosalind-for-life-sciences-research) | gpt-rosalind-discovery (short context) | $5.00 | $25.00 | $0.50 | - | - |
| Life Sciences — Trusted Access: [Rosalind](https://help.openai.com/en/articles/20001193-gpt-rosalind-for-life-sciences-research) | gpt-rosalind-discovery (long context) | - | - | - | - | - |
| <a id="legal-model-configurations"></a>Legal model configurations | gpt-6.2-astra-law (short context) | $8.00 | $40.00 | $0.40 | $10.00 | $20.00 |
| Legal model configurations | gpt-6.2-astra-law (long context) | $16.00 | $60.00 | $0.80 | $20.00 | $40.00 |
| Legal model configurations | gpt-6-astra-law (short context) | $10.00 | $50.00 | $1.00 | - | - |
| Legal model configurations | gpt-6-astra-law (long context) | $20.00 | $75.00 | $2.00 | - | - |
| <a id="healthcare-model-configurations"></a>Healthcare model configurations | gpt-6.3-astra-healthcare (short context) | $8.00 | $40.00 | $0.40 | $10.00 | $20.00 |
| Healthcare model configurations | gpt-6.3-astra-healthcare (long context) | $16.00 | $60.00 | $0.80 | $20.00 | $40.00 |
| Healthcare model configurations | gpt-6.2-astra-healthcare (short context) | $8.00 | $40.00 | $0.40 | $10.00 | $20.00 |
| Healthcare model configurations | gpt-6.2-astra-healthcare (long context) | $16.00 | $60.00 | $0.80 | $20.00 | $40.00 |
| Healthcare model configurations | gpt-6.2-sol-healthcare (short context) | $2.00 | $10.00 | $0.10 | $2.50 | $5.00 |
| Healthcare model configurations | gpt-6.2-sol-healthcare (long context) | $4.00 | $15.00 | $0.20 | $5.00 | $10.00 |
| Healthcare model configurations | gpt-6-astra-healthcare (short context) | $10.00 | $50.00 | $1.00 | - | - |
| Healthcare model configurations | gpt-6-astra-healthcare (long context) | $20.00 | $75.00 | $2.00 | - | - |
| Healthcare model configurations | gpt-6.1-sol-healthcare (short context) | $2.00 | $10.00 | $0.10 | - | - |
| Healthcare model configurations | gpt-6.1-sol-healthcare (long context) | $4.00 | $15.00 | $0.20 | - | - |
| Healthcare model configurations | gpt-6.1-terra-healthcare (short context) | $1.00 | $5.00 | $0.05 | $1.25 | $2.50 |
| Healthcare model configurations | gpt-6.1-terra-healthcare (long context) | $2.00 | $7.50 | $0.10 | $2.50 | $5.00 |
| Healthcare model configurations | gpt-6-luna-healthcare (short context) | $0.10 | $0.50 | $0.01 | $0.125 | $0.25 |
| Healthcare model configurations | gpt-6-luna-healthcare (long context) | $0.20 | $0.75 | $0.02 | $0.25 | $0.50 |
| ChatGPT | chat-latest | $5.00 | $30.00 | $0.50 | - | - |
| Codex | gpt-5.3-codex | $1.75 | $14.00 | $0.175 | - | - |
| Search | gpt-5-search-api | $1.25 | $10.00 | $0.125 | - | - |
| Embedding | text-embedding-3-small | $0.02 | - | - | - | - |
| Embedding | text-embedding-3-large | $0.13 | - | - | - | - |
| Embedding | text-embedding-ada-002 | $0.10 | - | - | - | - |
| Moderation | omni-moderation-latest | Free | - | - | - | - |

For GPT-6 Astra for Law, GPT-6.2 Astra for Law, GPT-6 Rosalind, and the Healthcare model configurations listed here, promotional pricing is available at least through December 31, 2026. Regional processing (data residency) endpoints are charged a 10% uplift for models released on or after March 5, 2026. For standalone FedRAMP endpoints, GPT-6 Rosalind rates are 10% above the corresponding global rates.

    

    

      
Fast


      
### Grouped Pricing Table data

| Category | Model | Input | Output | Cached input |
| --- | --- | --- | --- | --- |
| Healthcare model configurations | gpt-6.3-astra-healthcare (short context) | $16.00 | $80.00 | $0.80 |
| Healthcare model configurations | gpt-6.3-astra-healthcare (long context) | $32.00 | $120.00 | $1.60 |
| Healthcare model configurations | gpt-6.2-astra-healthcare (short context) | $16.00 | $80.00 | $0.80 |
| Healthcare model configurations | gpt-6.2-astra-healthcare (long context) | $32.00 | $120.00 | $1.60 |
| Healthcare model configurations | gpt-6.2-sol-healthcare (short context) | $4.00 | $20.00 | $0.20 |
| Healthcare model configurations | gpt-6.2-sol-healthcare (long context) | $8.00 | $30.00 | $0.40 |
| Healthcare model configurations | gpt-6-astra-healthcare (short context) | $20.00 | $100.00 | $2.00 |
| Healthcare model configurations | gpt-6-astra-healthcare (long context) | $40.00 | $150.00 | $4.00 |
| Healthcare model configurations | gpt-6.1-sol-healthcare (short context) | $4.00 | $20.00 | $0.20 |
| Healthcare model configurations | gpt-6.1-sol-healthcare (long context) | $8.00 | $30.00 | $0.40 |
| Healthcare model configurations | gpt-6.1-terra-healthcare (short context) | $2.00 | $10.00 | $0.10 |
| Healthcare model configurations | gpt-6.1-terra-healthcare (long context) | $4.00 | $15.00 | $0.20 |
| Healthcare model configurations | gpt-6-luna-healthcare (short context) | $0.20 | $1.00 | $0.02 |
| Healthcare model configurations | gpt-6-luna-healthcare (long context) | $0.40 | $1.50 | $0.04 |
| Codex | gpt-5.3-codex | $3.50 | $28.00 | $0.35 |

Regional processing (data residency) endpoints are charged a 10% uplift for models released on or after March 5, 2026.







<a id="built-in-tools"></a>

Tools
