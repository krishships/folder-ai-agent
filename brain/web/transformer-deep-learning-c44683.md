Transformer (deep learning). Source: https://en.wikipedia.org/wiki/Transformer_(deep_learning)
In deep learning, the transformer is a family of artificial neural network architectures based on the multi-head attention mechanism, in which input data such as text, images, or audio is converted to a sequence of numerical representations called tokens, and each token is converted into a vector through an embedding layer. Each decoder layer contains two attention sublayers: cross-attention for incorporating the output of encoder, and self-attention for "mixing" information among the input tokens to the decoder. One set of matrices is called an attention head, and each layer in a transformer model has multiple attention heads.

Topics of Transformer (deep learning): attention, transformer, model, tokens, decoder, encoder, sequence, token.

At each layer, each token is then contextualized within the scope of the context window with other tokens via a parallel multi-head attention mechanism, allowing the signal for key tokens to be amplified and less important tokens to be diminished. The original encoder–decoder Transformer was introduced in the paper "Attention Is All You Need," submitted to arXiv on 2017-06-12.

Like earlier seq2seq models, the original transformer model used an encoder–decoder architecture. The purpose of each encoder layer is to create contextualized representations of the tokens, where each representation corresponds to a token that "mixes" information from other input tokens via self-attention mechanism.

This mechanism can also be called the encoder–decoder attention. In contrast, the cross-attention mechanism attends to the output vectors of the encoder, which is computed before the decoder starts decoding.

Encoder-only models are also called "all-to-all" or "BERT-like" because their self-attention can generally use the full input sequence. A "decoder-only" Transformer has causal self-attention and feed-forward layers, with no separate encoder or encoder–decoder cross-attention. In the original design, each decoder layer includes causal self-attention, cross-attention to encoder representations, and a feed-forward network; later models vary these details.
