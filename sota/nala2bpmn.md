# Nala2BPMN: Automating BPMN Model Generation with Large Language Models

**Abstract.** Nala2BPMN is a web-based tool that automates the gener-
ation of business process models from textual descriptions using large
language models (LLMs). It employs a hybrid approach, breaking down
tasks into steps to improve accuracy and reduce errors. The tool effi-
ciently handles both simple and complex descriptions, as well as incom-
plete inputs. A qualitative evaluation by experts found Nala2BPMN to
produce accurate and understandable models, highlighting its effective-
ness in dealing with diverse process description complexities.

## Introduction

Business process modeling is essential for organizations to formalize, analyze,
and improve workflows [2]. BPMN (Business Process Model and Notation) dia-
grams are widely used for this purpose, but their creation traditionally requires
significant manual effort and expertise. While manual modeling can be accurate,
it is time-consuming, and automating BPMN diagram generation poses several
challenges. One key issue is handling complex or incomplete descriptions. Tex-
tual descriptions of business processes, often provided by non-experts, tend to
be ambiguous or lack crucial details, which makes it difficult for current automated
tools to interpret them accurately.

Existing solutions in this domain have utilized Natural Language Process-
ing (NLP) techniques to automatically generate process models from textual
descriptions [3]. These approaches often depend on rule-based templates [1] or
deep learning methods [6] to extract process-related information. Although ef-
fective for well-structured text, such methods face difficulties in handling diverse
writing styles, domain-specific terminology, and the ambiguity typically found in
informal descriptions [9]. Additionally, these methods require large, high-quality
datasets for training, which are often scarce or difficult to obtain [4]. Conse-
quently, NLP-based techniques may fail to capture the full complexity of business
processes or generate incomplete models.

Recently, Large Language Models (LLMs) have been applied to business pro-
cess modeling, given their advanced capabilities in comprehending and generat-
ing human-like text [7]. LLM-based approaches aim to generate process models
in a single step by converting textual descriptions directly into formal process
representations. While promising, these methods also face substantial challenges,
as LLMs are prone to generating hallucinationsintroducing or misinterpreting in-
formationespecially in complex situations. Furthermore, when handling lengthy
or vague process descriptions, LLMs tend to produce unstable or illogical struc-
tures, reducing their reliability for real-world business applications.

In response to these challenges, we introduce Nala2BPMN, a web-based tool
designed to automate the generation of BPMN models from textual descriptions
using Large Language Models (LLMs). Nala2BPMN addresses the limitations
of previous approaches by employing a hybrid method that breaks the model
generation process into manageable steps, ensuring higher accuracy and logical
consistency. The tool is capable of handling both simple and complex process
descriptions, including incomplete or ambiguous inputs, by interpreting the text
in stages to ensure that key elements are captured accurately. Nala2BPMN is
available online for public use [a] and includes a video tutorial to explain its
functionality [b].

## Design and Main features

Nala2BPMN adopts a hybrid approach that integrates the reasoning capabilities
of LLMs with deterministic algorithms, handling the complexity of converting
unstructured text into a formalized BPMN model in distinct phases. This ap-
proach ensures higher accuracy and logical consistency, minimizing errors like
hallucinations or entity extraction issues common in fully LLM-driven methods.

**System Architecture.** The architecture of Nala2BPMN consists of two pri-
mary modules: the LLM-based module and the structured algorithmic module.
The system is designed to separate the natural language processing phase from
the model construction phase, thereby minimizing errors and inconsistencies.
The key components of the architecture are:

– **LLM-based Module:** This module is responsible for text understanding
and entity extraction. It leverages the LangChain framework [c] to manage
prompt generation, allowing the tool to handle incomplete or ambiguous
descriptions effectively.
– **Structured Algorithmic Module:** After extracting key entities such as
tasks, events, and gateways, this module constructs a BPMN model based
on BPMN 2.0 standards. It ensures that loops, branches, and other BPMN-
specific structures are accurately represented [d].

The overall architecture is illustrated in [Figure 1], which outlines how these
modules interact with each other to generate BPMN models from textual de-
scriptions.

[Figure 1 - General architecture of Nala2BPMN](./nala2pmn-assets/figure1.png)

In addition to the core modules, the backend is built using Flask [e], which man-
ages communication between the frontend and the LLM processing module. The
frontend is developed with Vite [f], ensuring a fast and user-friendly interface.
The visualization of the BPMN models is handled by the *bpmn-visualization library*
[g], which provides interactive representations of the generated BPMN models.

Prompt Completion & Structuredness. Upon receiving the user prompt,
this component prompts the LLM to reformulate and, if needed, complete the
user description into a structured format for easier extraction. [Figure 2] illustrates
our prompt template, designed following best practices in prompt engineering
[8]. The terms in curly brackets serve as placeholders filled with actual values.

All prompts share a consistent structure. *Role play*: Assigns a specific role
to the LLM, such as acting as an expert process owner; *Context*: Provides es-
sential information for the LLM, including definitions related to processes and
process modeling; *Task & Specific instructions*: Explains the general task such
as reformulating and completing missing information, and details task expec-
tations, such as describing termination points and the logical order of steps;
*Output format & examples*: Specifies the desired output format, which is simple
text for reformulation, and includes examples for the LLM to follow, like process
descriptions and their reformulations; *Prompt input*: Provides the input, which
is the initial user-provided process description, for the LLM to process.

[Figure 2 - Excerpt of the *Prompt Completeness & Structuredness* prompt template](./nala2pmn-assets/figure2.png)

Text Understanding and Entity Extraction. In the first phase, Nala2BPMN
processes textual descriptions using an LLM to extract key elements such as
tasks, events, and gateways. The LangChain framework manages prompt generation
and response flow [h], allowing for better handling of incomplete or am-
biguous inputs. Extracted elements are then structured into a logical flow, which
ensures completeness before proceeding to the next phase.

**Scalability and Flexibility**. Nala2BPMN is versatile and flexible, adapt-
ing to a variety of input types, from well-defined descriptions to incomplete or
ambiguous inputs. In cases where information is missing, our first step is to
reformulate and complete the missing information in the textual description.

**Interactive User Validation**. One of the key features of Nala2BPMN is its
interactive validation functionality. Users can review the extracted process ele-
ments before finalizing the BPMN model by modifying the reformulated textual
description.

**Visualization and Export**. The tool incorporates the *bpmn-visualization*
library to visualize the generated BPMN models, allowing users to interact with
and review them. Users can download the final models in BPMN 2.0 format,
making it easier to integrate the diagrams into any Business Process Manage-
ment Suite (BPMS) for further refinement or execution.

## Tool Maturity

Nala2BPMN has reached a mature stage of development and has been tested ex-
tensively with real-world business process descriptions. The tool has been evalu-
ated against publicly available datasets such as the PET dataset, which includes
complex process descriptions commonly found in real business environments.
Nala2BPMN has proven its capability to generate accurate and coherent BPMN
models, and its modular architecture makes it efficient and cost-effective for
organizations.

### Performance Evaluation

During testing, Nala2BPMN demonstrated strong performance in terms of ac-
curacy, token efficiency, model completeness, and cost efficiency. Compared to
ProMoAI [7], Nala2BPMN produced more coherent BPMN models while using
fewer tokens, making it a cost-effective solution for organizations relying on paid
API services [i].

A comprehensive evaluation was conducted with BPM professionals and aca-
demics using textual descriptions from the publicly available PET dataset [5],
which includes 47 textual descriptions and their corresponding BPMN models.
A subset of eight descriptions (1.3, 3.2, 3.5, 3.6, 4.1, 5.4, 6.3, and 6.4) was
selected for testing, and Nala2BPMN consistently outperformed other tools in
both qualitative and quantitative evaluations.

Key results from the qualitative evaluation include:

– **Understandability**: Nala2BPMN received an average score of 4.5/5, com-
pared to 3.2 for ProMoAI.
– **Correctness**: Nala2BPMN scored 4.6/5, while ProMoAI scored 3.1, with
fewer logical errors observed in Nala2BPMN’s models.
– **Completeness**: Nala2BPMN averaged a score of 4.4/5, outperforming Pro-
MoAI’s score of 3.0.
– **Relevance**: Nala2BPMN received a score of 4.5/5, compared to 3.3 for
ProMoAI, for including only relevant elements.
– **Ease of Updating**: Nala2BPMN was rated 4.7/5, while ProMoAI scored
3.0, with experts noting the ease of modifying Nala2BPMN’s models

In the quantitative evaluation, Nala2BPMN demonstrated a 40% reduction in
token usage compared to ProMoAI based on the same process descriptions men-
tioned below, which translates to significant cost savings when using paid APIs
such as OpenAI’s GPT models. This efficiency makes Nala2BPMN a more eco-
nomical choice for organizations, particularly those generating multiple BPMN
models.

These results confirm that Nala2BPMN not only produces more accurate
and logically sound models but also reduces costs, making it an ideal tool for
both small and large scale business process modeling [j].

### Web Deployment and Availability

Nala2BPMN is available as a web-based application, providing users with easy
access to the tool without the need for installation or configuration. The web
interface (see [Figure 3]) is designed to offer a seamless experience for users
who need to quickly convert text descriptions into BPMN models. It allows users
to generate, review, and refine models efficiently. Additionally, the tool supports
the export of BPMN diagrams in standard formats, making it easy to integrate
the models into any Business Process Management Suite (BPMS) for further
use.

[Figure 3 - Screenshot of Nala2BPMN tool](./nala2pmn-assets/figure3.png)

The tool operates using OpenAIs API keys [k], and users can connect their
own OpenAI key to access different versions of GPT models (GPT-3.5, GPT-
4-turbo, GPT-4o). This flexibility allows users to choose the model that best
fits their needs, balancing cost and performance. For users looking to reduce
costs, Nala2BPMN enables the use of smaller models for simpler tasks through
its decomposed approach

## Conclusion & Future works

Nala2BPMN offers a powerful and efficient solution for automating BPMN model
generation from textual descriptions. By combining the language understanding
capabilities of LLMs with a structured algorithmic approach, the tool addresses
many challenges associated with fully automated BPMN generation, such as
logical inconsistencies and incomplete model extraction. Its interactive interface
ensures that users remain in control of the modeling process, enabling them to
refine and adjust extracted entities before finalizing the BPMN diagram. The
decomposed approach also opens the door to assigning the divided tasks based
on their complexity to smaller LLM models, reducing costs.

Moving forward, we plan to extend the capabilities of Nala2BPMN by in-
corporating additional BPMN elements, such as data objects, message flows,
and swimlanes, which are not yet covered in the current version. This will make
the tool even more versatile and applicable to more complex process modeling
scenarios. Another area of focus will be improving the tools integration with
existing BPM platforms. By enabling direct execution of the generated mod-
els within BPM software suites, we aim to provide users with a more seamless
transition from process modeling to process execution and analysis.

## References

1. van der Aa, H., Ciccio, C.D., Leopold, H., Reijers, H.A.: Extracting
declarative process models from natural language. In: Advanced Information
Systems Engineering - 31st International Conference, CAiSE. Lecture Notes in
Computer Science, vol. 11483, pp. 365–382 (2019)
2. Alotaibi, Y.: Business process modelling challenges and solutions: a literature
review. J. Intell. Manuf. 27(4), 701–723 (2016)
3. Bellan, P., Dragoni, M., Ghidini, C.: Process extraction from text: state of
the art and challenges for the future. CoRR abs/2110.03754 (2021)
4. Brown, T.B., et al.: Language models are few-shot learners. In: Advances in Neu-
ral Information Processing Systems 33: Annual Conference on Neural Information
Processing Systems, NeurIPS, virtual (2020)
5. Friedrich, F., Mendling, J., Puhlmann, F.: Process model generation from natural
language text. In: Advanced Information Systems Engineering - 23rd International
Conference, CAiSE. Lecture Notes in Computer Science, vol. 6741, pp. 482–496
(2011)
6. Han, X., Hu, L., Mei, L., Dang, Y., Agarwal, S., Zhou, X., Hu, P.: A-BPS: automatic
business process discovery service using ordered neurons LSTM. In: 2020 IEEE
International Conference on Web Services, ICWS. pp. 428–432 (2020)
7. Kourani, H., Berti, A., Schuster, D., van der Aalst, W.M.P.: Process modeling
with large language models. In: Enterprise, Business-Process and Information Systems
Modeling - 25th International Conference, BPMDS. Lecture Notes in Business In-
formation Processing, vol. 511, pp. 229–244 (2024)
8. Sahoo, P., Singh, A.K., Saha, S., Jain, V., Mondal, S., Chadha, A.: A systematic
survey of prompt engineering in large language models: Techniques and applications.
CoRR abs/2402.07927 (2024)
9. Teubner, T., Flath, C.M., Weinhardt, C., van der Aalst, W.M.P., Hinz, O.: Welcome
to the era of chatgpt et al. Bus. Inf. Syst. Eng. 65(2), 95–101 (2023)

a. Tool available here: https://nala2bpmn.bonitapps.com/
b. Video available here: https://github.com/NourEldin-Ali/NaLa2BPMN
c. https://github.com/langchain-ai
d. Details of the structured algorithm available here: https://github.com/NourEldin-Ali/NaLa2BPMN
e. https://github.com/pallets/flask/
f. https://github.com/vitejs/vite
g. https://github.com/process-analytics/bpmn-visualization-js
h. Details of the output format available here: https://github.com/NourEldin-Ali/NaLa2BPMN
i. https://openai.com/api/pricing/
j. More details available here: https://github.com/NourEldin-Ali/NaLa2BPMN
k. 13 https://openai.com/index/openai-api/
