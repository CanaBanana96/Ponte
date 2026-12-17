# Review aspects: coverage and a sample to read by hand

40,950 written reviews in the warehouse, tagged by the word rules in src/ponte/aspects.py (21 aspects in 6 families).

## Coverage: share of written reviews with at least one label

| Star tier | Written reviews | Old themes (themes.py) | Aspects | Aspects, leaving out general opinion |
|---|---|---|---|---|
| 1★ | 8,744 | 74.3% | 89.8% | 87.3% |
| 2★ | 2,145 | 66.1% | 87.2% | 83.6% |
| 3★ | 3,556 | 59.3% | 86.2% | 76.4% |
| 4★ | 5,970 | 64.3% | 89.2% | 71.5% |
| 5★ | 20,535 | 76.3% | 93.4% | 73.2% |
| All | 40,950 | 72.1% | 91.1% | 76.8% |

## Share of written reviews that mention each family and aspect, by star tier

A review can mention several aspects, so the columns do not add up to 100%.

| Family | Aspect | Polarity in the words | 1★ | 2★ | 3★ | 4★ | 5★ |
|---|---|---|---|---|---|---|---|
| **Delivery** | any | | 54.1% | 46.4% | 40.6% | 39.4% | 44.9% |
| Delivery | late or never arrived (`late_or_missing_parcel`) | negative | 41.1% | 27.5% | 18.2% | 6.2% | 1.5% |
| Delivery | early or on time (`early_or_on_time`) | positive | 3.2% | 7.6% | 14.3% | 30.3% | 42.3% |
| Delivery | item missing from the order (`missing_item`) | negative | 12.4% | 13.9% | 9.8% | 2.8% | 0.5% |
| Delivery | packaging (`packaging`) | from the text model | 2.1% | 3.5% | 3.8% | 3.9% | 4.0% |
| **Product** | any | | 25.9% | 34.6% | 34.1% | 32.5% | 28.7% |
| Product | quality, material or finish (`quality_material`) | from the text model | 6.2% | 9.4% | 10.5% | 10.1% | 10.5% |
| Product | defect, broken or not working (`defect_not_working`) | negative | 7.5% | 10.1% | 6.9% | 3.2% | 0.8% |
| Product | as described or as expected (`as_described`) | positive | 1.7% | 2.6% | 5.3% | 11.6% | 11.4% |
| Product | wrong item or not as described (`not_as_described`) | negative | 11.3% | 10.2% | 6.9% | 2.3% | 0.6% |
| Product | size or fit (`size_fit`) | from the text model | 1.7% | 3.4% | 4.2% | 2.7% | 1.0% |
| Product | looks or colour (`looks_colour`) | from the text model | 2.7% | 5.5% | 6.4% | 6.6% | 6.5% |
| Product | how well it works (`performance`) | from the text model | 1.2% | 1.9% | 2.5% | 3.2% | 3.1% |
| **Price and value** | any | | 7.0% | 7.7% | 6.9% | 5.7% | 4.3% |
| Price and value | price or value for money (`value_for_money`) | from the text model | 6.3% | 7.0% | 6.0% | 5.1% | 4.2% |
| Price and value | shipping cost (`freight_cost`) | from the text model | 1.0% | 1.2% | 1.9% | 1.1% | 0.2% |
| **Seller and support** | any | | 44.3% | 31.6% | 23.5% | 15.3% | 15.4% |
| Seller and support | seller, store or stock (`seller_stock`) | from the text model | 17.2% | 12.9% | 9.2% | 8.8% | 11.4% |
| Seller and support | support and replies (`support_reply`) | from the text model | 19.2% | 10.8% | 7.3% | 3.9% | 3.2% |
| Seller and support | communication and order updates (`communication`) | from the text model | 12.7% | 9.4% | 6.6% | 3.4% | 1.5% |
| Seller and support | refund, return or exchange (`refund_return`) | from the text model | 15.6% | 9.1% | 5.8% | 1.8% | 0.5% |
| **Recommendation** | any | | 6.1% | 5.7% | 5.5% | 11.0% | 19.5% |
| Recommendation | recommends or would buy again (`recommend_buy_again`) | positive | 0.9% | 2.2% | 4.1% | 10.8% | 19.4% |
| Recommendation | would not buy again or recommend (`would_not_buy_again`) | negative | 5.4% | 3.7% | 1.4% | 0.2% | 0.1% |
| **General opinion** | any | | 22.3% | 22.4% | 32.6% | 53.6% | 68.1% |
| General opinion | general praise (`general_praise`) | positive | 4.9% | 11.2% | 25.9% | 51.3% | 67.5% |
| General opinion | general complaint (`general_complaint`) | negative | 18.3% | 12.8% | 8.3% | 3.4% | 1.2% |

## Sample to read by hand (optional)

5 reviews per aspect, drawn at random with seed 42. The English is a machine translation, for reading only. The last column is left empty on purpose: fill it by hand with y or n to estimate how often the rule is right.

| Aspect | Star | Review (Portuguese) | English (machine translation) | Correct? (y/n) |
|---|---|---|---|---|
| late or never arrived | 3★ | Nao recebi o produto ainda o correio ainda nao mr entregou ..estou esperando era pra eu ter recebido dia 24/4. | I haven't received the product yet. The delivery still hasn't arrived. I'm waiting, I was expecting to receive it on April 24. |  |
| late or never arrived | 1★ | Falta peça no produto, estou aguardando a troaca da mercadoria. | The product is missing a part, I am waiting for the exchange of the merchandise. |  |
| late or never arrived | 1★ | Gostaria de saber pq o produto não foi entregue. Gostaria de uma solução | I would like to know why the product was not delivered. I would like a solution. |  |
| late or never arrived | 1★ | Pedido realizado dia 04/01, e até hoje dia 31/01, o pedidk está "aguardando nota fiscal" e não foi entregue. | Order was requested on January 4th, and until today, January 31st, the order is "waiting for the invoice" and has not been delivered. |  |
| late or never arrived | 1★ | não recebi ainda, e nem fui avisada que atrasaria | I haven't received it yet, and I wasn't informed that it would be delayed. |  |
| early or on time | 5★ | Confesso q fiquei receosa por não conhecer o parceiro ...mas a mochila chegou bem embalada e antes do prazo. E é exatamente como na foto.Gostei bastante.Recomendo. | I confess that I was a bit disappointed not to know the partner... but the backpack arrived well packed and before the deadline. And it's exactly like the photo. I liked it a lot. I recommend. |  |
| early or on time | 5★ | Recomendo a compra. Produto com bom preço e entrega antes do prazo. | I recommend the purchase. The product has a good price and delivery before the deadline. |  |
| early or on time | 5★ | entrega rápida... produto bem embalado | fast delivery... product well packaged |  |
| early or on time | 5★ | entrega rápida.tudo certo. | fast delivery. everything was correct. |  |
| early or on time | 4★ | Recebi exatamente o que esperava. As demais encomendas de outros vendedores atrasaram, mas esta chegou no prazo. | I received exactly what I expected. The other orders from other sellers were delayed, but this one arrived on time. |  |
| item missing from the order | 1★ | Até o momento, recebi apenas um dos produtos. Falta entregar o outro. | I have received only one of the products so far. The other one is still to be delivered. |  |
| item missing from the order | 1★ | Comprei 02 ventiladores e entregaram apenas 01 ventilador. Nota Fiscal 000580 Minha ajudante que recebeu. quando cheguei em casa, percebi que só entregaram 01 ventilador e paguei por 02. | I bought 02 fans and they delivered only 01 fan. Invoice 000580 My helper received it. When I got home, I realized they only delivered 01 fan and I paid for 02. |  |
| item missing from the order | 4★ | Produtos mto bom!Apesar do medidor nao vim de acordo com o pedido!era pra ser com 2medidas e veio só com uma! Mas esta tdo certo! | The products are very good! Despite the meter not coming as requested, it was supposed to be with 2 measurements and only came with one! But everything is correct! |  |
| item missing from the order | 3★ | Boas almofadas pelo valor porém falta um pouco mais de enchimento. | Good pillows for the price, but a bit less filling. |  |
| item missing from the order | 5★ | Produto bom. Apenas uma ressalva .... os Correios já foram mais eficientes | The product is good. The only reservation is that the Correios (post office) have become more efficient. |  |
| packaging | 1★ | Embalagem do produto totalmente descuidada, produto delicado sem nenhum tipo de proteção. | The packaging of the product was completely neglected, the delicate product had no type of protection. |  |
| packaging | 1★ | Ainda estou aguardando a terceira unidade. Só vieram duas unidades amarradas por um barbante em embalagens individuais. Eu acho que deveriam entregar todos os produtos em uma única entrega. | I'm still waiting for the third unit. Only two units came, tied together with a rope in individual packaging. I think they should deliver all the products in a single delivery. |  |
| packaging | 4★ | produto bom e barato , atende o que propõe o fabricante, , entrega rapiada e antes do prazo, bem embalado, recomendo. | The product is good and cheap, it meets what the manufacturer promises, fast delivery and before the deadline, well packaged, I recommend. |  |
| packaging | 5★ | Produto bem embalado com NF,tudo bem certinho.Parabéns. | Product well packaged with NF, everything is fine. Congratulations. |  |
| packaging | 4★ | O produto veio bem embalado, em perfeito estado. É um pouco complicado de montar. | The product arrived well packaged, in perfect condition. It's a bit complicated to assemble. |  |
| quality, material or finish | 5★ | Eu gostei muito porque entregou o aparelho celular bem antes da data E é isso que nós precisamos qualidade rapidez e Transparência | I really liked it because it delivered the cell phone well before the date. And that's what we need: quality, speed and transparency. |  |
| quality, material or finish | 1★ | produto inferior ao esperado. Desejo devolve lo. | Product was not as expected. I want to return it. |  |
| quality, material or finish | 4★ | Produto de boa qualidade. Custo benefício ótimos e a entrega foi antes do previsto. | Product of good quality. Good price and benefit ratio, and delivery was ahead of schedule. |  |
| quality, material or finish | 4★ | O produto não é de boa qualidade, e seu resultado não é o esperado! Acho que perdi dinheiro. | The product is not of good quality, and the result is not what I expected. I think I lost money. |  |
| quality, material or finish | 1★ | Chateada com a demora! Sempre compro da lannister e isso nunca tinha acontecido | Frustrated with the delay! I always buy from Lannister and this has never happened before. |  |
| defect, broken or not working | 1★ | Produto com defeito e sem retorno de targaryen. | Product with defect and no return. |  |
| defect, broken or not working | 2★ | O produto chegou em 2 entregas, só que bem mal embalado, sem aviso de frágil, num papel pardo. Entregaram 2 pacotes em um dia e um pacote no outro. Pacote amassado nas pontas, peças quebradas. Absurdo | The product arrived in 2 deliveries, but it was very poorly packaged, without any warning that it was fragile, on a brown paper. They delivered 2 packages in one day and another package the next day. The package was crushed at the edges, with broken pieces. It's absurd. |  |
| defect, broken or not working | 1★ | O produto veio com defeito | The product arrived with a defect. |  |
| defect, broken or not working | 5★ | Além de muita organização desde a emissão da nota fiscal o produto foi entregue sem nenhuma avaria! | The product was delivered without any damage, and there was a lot of organization from the moment the invoice was issued. |  |
| defect, broken or not working | 1★ | Boa tarde, Ao receber o produto,no caso um relógio, a pulseira do mesmo já estava com havaria e em seguida quando coloquei o horário correto em alguns minutos o relógio parou e não voltou a funcionar | Good afternoon, When I received the product, which was a watch, the watchband already had scratches and then when I set the correct time in a few minutes, the watch stopped working and didn't turn back on. |  |
| as described or as expected | 4★ | Entrega antes do prazo e produto muito bom como descrito!! | Delivery before the deadline and the product is very good as described!! |  |
| as described or as expected | 5★ | Correspondeu as minhas expectativas! Bela cortina e ótimo acabamento. Excelente produto. Super recomendo. | It met my expectations! Beautiful curtain and excellent finish. Excellent product. I highly recommend it. |  |
| as described or as expected | 5★ | atendeu minhas expectativas | met my expectations |  |
| as described or as expected | 5★ | A transação ocorreu normalmente, conforme pedido. | The transaction occurred normally, as requested. |  |
| as described or as expected | 4★ | Produto conforme o anunciado e entregue muito rápido. | Product was as advertised and delivered very quickly. |  |
| wrong item or not as described | 1★ | Não estou satisfeita com o produto pedi um e veio outro. Comprei o produto com alça e veio uma capa. | I am not satisfied with the product. I ordered one but it came with another. I bought the product with a strap and it came with a cover. |  |
| wrong item or not as described | 1★ | Produto ruim de má qualidade. Laterais da cortina desfiando / desmanchando. Para um produto de 165,00, não condiz . Insatisfeito. | Bad product of poor quality. The sides of the curtain are coming apart / falling apart. For a product priced at 165.00, it doesn't match. I'm dissatisfied. |  |
| wrong item or not as described | 1★ | Não gostei do produto, na foto demonstra ter boa qualidade, mas pessoalmente deixa muito a desejar, totalmente diferente da foto apresentada, publicidade enganosa. | I didn't like the product, the picture shows it to have good quality, but personally it leaves much to be desired, totally different from the picture presented, misleading advertising. |  |
| wrong item or not as described | 1★ | Perfume chegou com embalagem diferente sem o logotipo da savana. Com fragrância fraca de pouca duração. Não parace ser o original da savana . Não fiquei satisfeita. | The perfume arrived with different packaging without the Savannah logo. The fragrance is weak and has short duration. It doesn't seem to be the original Savannah perfume. I'm not satisfied. |  |
| wrong item or not as described | 1★ | Eu recebi outro produto que é inferior, mas vou ficar mesmo assim, porque o valor do produto é baixo, e não vale a pena fazer a devolução, por causa do transtorno de ir no correio e aguardar resposta! | I received another product that is inferior, but I'm going to keep it anyway, because the product's value is low, and it's not worth doing a return, because of the hassle of going to the post office and waiting for a response. |  |
| size or fit | 3★ | A película é menor que a tela do celular. Mas a capinha é muito boa. | The movie is smaller than the phone screen. But the hood is very good. |  |
| size or fit | 1★ | Achei o produto muito pequeno e onde fica a "tela " com os botões do microondas sai com facilidade. Não tem um bom encaixe... | I found the product very small and where is the "screen" with the microwave buttons comes out easily. It doesn't have a good fit. |  |
| size or fit | 5★ | A bolsa é muito linda e de um material muito bom! Ainda sendo de um tamanho maior que imaginei. Recomendo !!! | The bag is very pretty and of very good material! It's still larger than I imagined. I recommend!!! |  |
| size or fit | 5★ | O produto veio todo bem embalado e serviu perfeitamente no meu 208, recomendo! | The product arrived well packaged and served perfectly in my 208, I recommend! |  |
| size or fit | 5★ | Entrega super rápida, chegou bem antes do esperado. O relógio é lindo, só é pequeno.. mas muito lindo! | Delivery was super fast, arrived before expected. The watch is beautiful, it's just small... but very beautiful! |  |
| looks or colour | 1★ | O produto foi entregue em outra cor. Solicitamos rosa e veio preta. Também veio em outro modelo e não conseguimos efetuar a troca pelo site. | The product was delivered in a different color. We asked for pink and it came black. Also, it came in a different model and we were unable to exchange it through the website. |  |
| looks or colour | 1★ | O relógio chegou com manchinhas perto da bateria. | The watch arrived with scratches near the battery. |  |
| looks or colour | 5★ | Bolsa linda e de qualidade. | Beautiful and of good quality bag. |  |
| looks or colour | 3★ | Só deveria cumprir com o que está no anuncio... Veio uma cor bem diferente do anuncio... | It should only match what's in the ad... Came a color very different from the ad. |  |
| looks or colour | 1★ | O tom da cor recebida não esta de acordo com o tom exibido no site. recebi um rosa escuro enquanto quando comprei no site a cor era um rosa claro. | The color received does not match the tone shown on the website. I received a dark pink when I bought it on the website, but the color was a light pink. |  |
| how well it works | 5★ | A loja foi muito rápida no envio, recebi tudo certo e de forma eficiente. Grata! | The store was very fast with shipping, I received everything correctly and efficiently. Thank you! |  |
| how well it works | 4★ | Muito rápido e eficiência..... | Very fast and efficient... |  |
| how well it works | 5★ | Linda mesa com um tamanho ideal,muito util e pratica | Nice table with an ideal size, very useful and practical. |  |
| how well it works | 5★ | Grande e confortável. | Large and comfortable. |  |
| how well it works | 5★ | A loja é muito segura e tem uma entrega eficiente | The store is very secure and has efficient delivery. |  |
| price or value for money | 1★ | Não entraram em contato, apenas cancelaram o meu pedido | They didn't contact me, they just cancelled my order. |  |
| price or value for money | 1★ | Após transtornos com a primeira compra recebi um vale da loja para que outra compra fosse realizada com o valor, porém, no segundo pedido com o valor do vale houve um problema no pagamento | After the first purchase, I received a store credit to make another purchase with the value, however, in the second order with the store credit, there was a problem with the payment. |  |
| price or value for money | 3★ | preciso de ajuda este meu produto veio quebrado e desde que recebi estou entrando em contato com vocês e não tive nenhuma resposta.preciso de ajuda por favor ou vou procurar outros recursos me ajudem. | I need help, this product arrived broken and since I received it, I've been trying to contact you and I haven't had any response. I need help, please, or I'll look for other resources. |  |
| price or value for money | 1★ | Até o momento não recebi meu produto. Tento entrar em contato com a Lojas lannister e não consigo. O site dos Correios, empresa contratada para a entrega, não atualiza o status da entrega desde dia 1 | I haven't received my product yet. I'm trying to contact Lojas Lannister and can't. The postal service website, the company contracted for delivery, hasn't updated the delivery status since day 1. |  |
| price or value for money | 5★ | Amei o pendente. Lindo é relativamente barato | I liked the pendant. It's nice and relatively cheap. |  |
| shipping cost | 3★ | só acho que o frete é muito caro, eu evitaria comprar novamente | I only think that the shipping is too expensive, I would avoid buying again. |  |
| shipping cost | 1★ | loja pessima nao indicaria pra ninguem,.na lannister eu nao conpro mas nada 8 mercadoria que eu conprei so foi entregue 4 entregue nao eu tive de ir busca nos correio paguei fretepra nada | The store is very bad, I would not recommend it to anyone. I don't know about the Lannister, but the 8 items I bought were only delivered 4 times, I had to go to the post office to collect them, I paid for shipping, and nothing. |  |
| shipping cost | 3★ | Paguei pelo frete para dia 28 e até hj não chegou | I paid for shipping by the 28th and it hasn't arrived yet. |  |
| shipping cost | 3★ | Insatisfeita apenas em ter tido que ir retirar nas agências dos Correios, uma vez que paguei pelo frete. | I am dissatisfied only because I had to go to the post office branches to collect my package, since I paid for shipping. |  |
| shipping cost | 4★ | Fazer promoções com frete grátis | Offering free shipping promotions. |  |
| seller, store or stock | 5★ | A encomenda chegou antes da hora. Tudo veio conforme as especificações. Recomendo o vendedor. | The order arrived before the time. Everything came as specified. I recommend the seller. |  |
| seller, store or stock | 5★ | loja entregou tudo combinado e com nota fiscal muito bom | The store delivered everything combined and with a very good invoice. |  |
| seller, store or stock | 5★ | Chegou bem e antes do prazo...gostei muito, super indico...e parabenizo as Américanas pois acompanha tudo até o final da entrega... parabéns.. | It arrived well and on time... I liked very much, super recommend... and I congratulate the Americans because they accompany everything until the end of the delivery... congratulations. |  |
| seller, store or stock | 5★ | Todas as vezes que comprei no baratheon fui surpreendida pela rapidez na entrega, sempre chega antes do prazo. Isso sem falar na qualidade dos produtos... Me sinto super feliz em ser cliente de vcs. | Every time I bought at Baratheon, I was surprised by the speed of delivery, always arrives before the deadline. And not to mention the quality of the products... I feel super happy to be a customer of yours. |  |
| seller, store or stock | 5★ | Bom vendedor, recomendo | Good salesman, I recommend |  |
| support and replies | 1★ | Foi entregue um produto divergente do que eu havia comprado, além de não vir com todos os acessórios constantes na descrição do anuncio. Solicito providências urgentes. | The product was delivered different from what I had bought, and it didn't come with all the constant accessories described in the ad. I am requesting urgent action. |  |
| support and replies | 1★ | Comprei um produto e empresa enviou outro similar e mais barato. Entrei em contato e não responderam nada sobre a divergência. | I bought a product and the company sent me another similar one and cheaper. I contacted them and they didn't respond anything about the discrepancy. |  |
| support and replies | 1★ | Não recebi o produto até o momento... Segundo o site está entregue. Mas entregue à quem??? Eu não recebi. Pelo rastreio aparece PARADO nos correios do Rio de Janeiro. Aguardo retorno. | I haven't received the product yet... According to the site, it was delivered. But who did it get delivered to? I didn't receive it. The tracking shows that it's been stuck at the post office in Rio de Janeiro. I'm waiting for a response. |  |
| support and replies | 3★ | Boa tarde. Recebi apenas o livro coaching ministerial. Fico no aguardo de um retorno sobre o outro livro. Desde ja agradeço a atenção. Lincoln Santos Lopes. | Good afternoon. I only received the coaching ministerial book. I'm waiting for a response about the other book. I already thank you for the attention. Lincoln Santos Lopes. |  |
| support and replies | 1★ | Produto não chegou no prazo e não tive retorno do vendedor | Product did not arrive on time and I did not receive a return from the seller. |  |
| communication and order updates | 1★ | Só chegou uma licença com o selo da Microsoft e a outra veio impressa na nota fiscal, o que achei muito estranho. Além disso a licença não funciona. | Only one license came with the Microsoft seal and the other came printed on the invoice, which I found very strange. Additionally, the license does not work. |  |
| communication and order updates | 1★ | ainda recebi nada ele nem manda email pra falar que vai atrasar vou ficar aguardando se não chega segunda vou ter que ligar pra vcs | I still haven't received anything, he doesn't even send an email to let me know he's going to be late, I'll keep waiting, if it doesn't arrive on the second day, I'll have to call you. |  |
| communication and order updates | 1★ | consta que meu pedido foi entregue mas nao chegou ha possibilidade de informar assinatura de quem recebeu no local??? | It says that my order was delivered but there is no possibility of informing the signature of who received it at the location. |  |
| communication and order updates | 3★ | A demora da emissão da nota fiscal Após o pagamento não é aceitável | The delay in issuing the tax invoice is not acceptable. |  |
| communication and order updates | 1★ | Informaram q o produto não chegou nos correios em Porto Alegre, enviei mensagem e estou aguardando o retorno. | They told me that the product did not arrive at the post office in Porto Alegre, I sent a message and I am waiting for the return. |  |
| refund, return or exchange | 1★ | Pedi reembolso e sem resposta até momento | I asked for a refund and I haven't received a response yet. |  |
| refund, return or exchange | 5★ | Eu compro de tudo pelo stark, nunca precisei trocar nada, sempre chega antes e certinho, amo comprar no stark e nas lojas que entregam por eles tbm... | I buy everything from Stark, never had to exchange anything, always arrives on time and neat, I love buying at Stark and also the stores that deliver through them too... |  |
| refund, return or exchange | 3★ | mas quem for comprar tem q enviar msg extra informando exatamente como quer o produto. Encomendei na cor vermelha e veio na cor cinza. Claro q vou ficar c ele pois é cansativo só de pensar em trocar | If you're going to buy, you have to send an extra message informing exactly how you want the product. I ordered the red color and it came in gray. Of course, I'll keep it because it's annoying just thinking about having to exchange it. |  |
| refund, return or exchange | 2★ | Recebi apenas 1 memória quando deveriam ser duas. Quero devolver o produto, vou comprar de outro lugar q me garanta a entrega das duas juntas. | I received only 1 memory when I should have received 2. I want to return the product, I'm going to buy it from another place that guarantees the delivery of the 2 together. |  |
| refund, return or exchange | 1★ | Falta de atenção descreve o vendedor. Os itens não estavam de acordo com o anúncio. Quero o dinheiro de volta acrescido de R$20,20 da postagem que tive que pagar. | The seller lacks attention. The items were not in accordance with the ad. I want my money back, plus R$20.20 of the posting fee. |  |
| recommends or would buy again | 5★ | Rápida, recomendo | Fast, I recommend. |  |
| recommends or would buy again | 5★ | Gostei muito loja recomendável! | I really liked the store, it's recommended! |  |
| recommends or would buy again | 5★ | Cumpriu o prazo certinho e o produto é lindo. Recomendo! | He met the deadline and the product is nice. I recommend! |  |
| recommends or would buy again | 5★ | Fiz a compra com entrega de 18 dias e me entregaram dentro de uma semana, o produto veio certinho. Adorei e recomendo. | I made a purchase with a 18-day delivery and they delivered it within a week, the product came exactly as expected. I loved it and I recommend it. |  |
| recommends or would buy again | 5★ | Recomendo foi entregue muito bem embalado e chegou muito antes do previsto. | I recommend it was delivered very well packaged and arrived very early than expected. |  |
| would not buy again or recommend | 5★ | Demorou muito para o produto chegar. Não compro mais no site | It took a long time for the product to arrive. I will not be buying again on the site. |  |
| would not buy again or recommend | 1★ | A película veio com várias marcas circulares, provavelmente provenientes da fabricação. Não recomendo a película. | I don't recommend this movie. |  |
| would not buy again or recommend | 2★ | É muito transparente, costura soltando e não veste como na foto, tenho outra capa, e essa sim é perfeita, sendo assim, não recomendo ninguém a comprar. | It's very transparent, the seam is coming undone and it doesn't look like the picture, I have another cover, and this one is perfect, so I wouldn't recommend anyone buying it. |  |
| would not buy again or recommend | 1★ | Mercadoria de pessima qualidade não tem nada a ver com a foto não indico. | Product of poor quality has nothing to do with the photo, I don't recommend. |  |
| would not buy again or recommend | 1★ | Comprei para presente de Natal dia 27/11, ou seja quase um mês antes, a promessa era dia 22. Portanto não me restou outra alternativa a não ser comprar outro. Portanto esse não preciso mais, | I bought it as a Christmas present on November 27th, which is almost a month before the promised date of November 22nd. Therefore, I had no other option but to buy another one. |  |
| general praise | 5★ | Produto excelente e ótima entrega, parabéns! | Product is excellent and great delivery, congratulations! |  |
| general praise | 5★ | Muito bom chegou bem antes do prazo | Very good, it arrived right on time. |  |
| general praise | 5★ | Super lindos meus muranos. | My beautiful mice. |  |
| general praise | 5★ | Gostei de mais de produto. | I liked the product more. |  |
| general praise | 1★ | O produto na parte de cima pareceu bom, mas a parte de baixo, de borracha sai um cheiro extremamente forte. Não consegui usar no carro, fiquei sufocado. Quimica da borracha é muito forte. | The top part of the product seemed good, but the bottom part, made of rubber, emits an extremely strong smell. I couldn't use it in the car, I felt suffocated. The chemistry of the rubber is very strong. |  |
| general complaint | 3★ | Tive muita dor de cabeça com minha compra!demorou mas foi resolvido!só pra constar,tive problemas com o site e não com a loja do produto!pelo menos com essa loja não!a mercadoria chegou no prazo! | I had a lot of headache with my purchase! It took a while but it was resolved! Just to note, I had problems with the site and not with the store of the product! At least with this store! The merchandise arrived on time! |  |
| general complaint | 2★ | Recebi o produto com problema, passei um Email com detalhes problema, até agora não tive respostas. | I received the product with a problem, I sent an email with the details of the problem, and so far I haven't received any responses. |  |
| general complaint | 1★ | mandaram uma cÂmera diferente da que pedi, e pior, com a tela riscada, cheio de manchas na parte frontal, sem adesivo de garantia e provavelmente equipamento usado recondicionado,absurdo!falta de étic | They sent a different camera than the one I asked for, and it's even worse, with a scratched screen, full of stains on the front, no warranty adhesive and probably used reconditioned equipment, absurd! Lack of ethics! |  |
| general complaint | 2★ | Muito ruim na hora de devolver o dinheiro | Very bad in terms of returning the money |  |
| general complaint | 1★ | uma vergonha de atrazo desmarcaram a entrega varias vezes e nao me entragrao nada e nem deram nenhuma satisfação. to toltalmente arrependida de ter comprado, e pretendo nunca mais comprar nada no site | A delivery was completely unsatisfactory, they kept sending it back several times and didn't even bother to give me any compensation. I am totally disappointed with the purchase and I will never buy anything on the site again. |  |
