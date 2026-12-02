/*
 * stm32g4_hc05.c
 *
 *  Created on: Sep 30, 2024
 *      Author: Nirgal
 */

#include "stm32g4_uart.h"
#include "stm32g4_hc05.h"


#define HC05_HEADER	0xAA

/*
 * Cette fonction est utilis�e pour permettre le dialogue en un PC reli� via la port s�rie virtuel de la sonde de d�bogage (via l'UART2)
 *   et un module HC-05 reli� � l'UART1 (PA9, PA10).
 *
 *  Son usage est g�n�ralement temporaire, le temps de la configuration du module HC-05 en mode AT.
 *
 *  Cette fonction doit �tre appel�e en d�but de main() apr�s HAL_init();
 *  Elle est blocante !
 */
void HC05_set_echo_for_AT_mode(void)
{
	BSP_UART_init(UART1_ID, 38400);		//vitesse n�cessaire pour la configuration du HC-05 en mode AT
	BSP_UART_init(UART2_ID, 115200);
	uint8_t c;
	volatile bool config_mode = false;
	while(config_mode)
	{
		if(BSP_UART_data_ready(UART1_ID))
		{
			c = BSP_UART_getc(UART1_ID);
			BSP_UART_putc(UART2_ID, c);
		}
		if (BSP_UART_data_ready(UART2_ID))
		{
			c = BSP_UART_getc(UART2_ID);
			BSP_UART_putc(UART1_ID, c);
		}

		//pour sortir de cette boucle, il suffit de passer config_mode � false � l'aide du d�bogueur.
	}

	BSP_UART_init(UART1_ID, 115200);	//vitesse du HC-05 en mode de communication normale (si vous avez configur� cette vitesse ainsi).
}

static hc05_rx_callback_t rx_callback = 0;

void HC05_init(hc05_rx_callback_t callback)
{
	rx_callback = callback;
	BSP_UART_init(HC05_UART_ID, HC05_BAUDRATE);
}

void HC05_send(uint8_t type, const uint8_t* payload, uint8_t len)
{
	if (len > HC05_MAX_PAYLOAD)
		return;
	uint8_t frame[HC05_MAX_PAYLOAD + 4];
	uint8_t chk = type ^ len;
	frame[0] = HC05_HEADER;
	frame[1] = type;
	frame[2] = len;
	for (uint8_t i = 0; i < len; i++)
	{
		frame[3 + i] = payload[i];
		chk ^= payload[i];
	}
	frame[3 + len] = chk;
	//Envoi par scrutation de TXE : l'IRQ de l'UART reste active, la reception continue pendant l'emission
	BSP_UART_impolite_force_puts_on_uart(HC05_UART_ID, frame, len + 4);
}

void HC05_process_rx(void)
{
	typedef enum{RX_HEADER, RX_TYPE, RX_LEN, RX_PAYLOAD, RX_CHK}rx_state_e;
	static rx_state_e st = RX_HEADER;
	static uint8_t type, len, idx, chk;
	static uint8_t buf[HC05_MAX_PAYLOAD];

	while (BSP_UART_data_ready(HC05_UART_ID))
	{
		uint8_t c = BSP_UART_get_next_byte(HC05_UART_ID);
		switch (st)
		{
			case RX_HEADER:
				if (c == HC05_HEADER)
					st = RX_TYPE;
				break;
			case RX_TYPE:
				type = c;
				chk = c;
				st = RX_LEN;
				break;
			case RX_LEN:
				len = c;
				chk ^= c;
				idx = 0;
				if (len > HC05_MAX_PAYLOAD)
					st = RX_HEADER;
				else
					st = (len == 0) ? RX_CHK : RX_PAYLOAD;
				break;
			case RX_PAYLOAD:
				buf[idx++] = c;
				chk ^= c;
				if (idx == len)
					st = RX_CHK;
				break;
			case RX_CHK:
				if (c == chk && rx_callback)
					rx_callback(type, buf, len);
				st = RX_HEADER;
				break;
		}
	}
}
