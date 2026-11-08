import {
  Body,
  Controller,
  Get,
  Headers,
  HttpException,
  HttpStatus,
  Logger,
  Post,
  UseGuards,
} from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';

import { randomUUID, timingSafeEqual } from 'node:crypto';

import { google } from 'googleapis';
import { ConnectedAccountProvider } from 'twenty-shared/types';
import { isDefined } from 'twenty-shared/utils';
import { Repository } from 'typeorm';

import { ConnectedAccountEntity } from 'src/engine/metadata-modules/connected-account/entities/connected-account.entity';
import { NoPermissionGuard } from 'src/engine/guards/no-permission.guard';
import { PublicEndpointGuard } from 'src/engine/guards/public-endpoint.guard';
import { GoogleOAuth2ClientProvider } from 'src/modules/connected-account/oauth2-client-manager/drivers/google/google-oauth2-client.provider';

type CreateEventBody = {
  ownerEmail: string;
  summary: string;
  description?: string;
  start: string;
  end: string;
  timeZone?: string;
  attendees?: string[];
};

// Vendas Soberana: creates Google Calendar events (with a Meet link) on the calendar of the CRM user
// who connected their Google account in Settings → Accounts, so scheduling from a deal works like
// HubSpot's meeting tool without any Google credential outside the CRM. Called by the n8n flow behind
// the deal's "Agendar reunião" button, authenticated with the VS_AGENDA_KEY shared secret.
@Controller('vs/agenda')
@UseGuards(PublicEndpointGuard, NoPermissionGuard)
export class VsAgendaController {
  private readonly logger = new Logger(VsAgendaController.name);

  constructor(
    private readonly googleOAuth2ClientProvider: GoogleOAuth2ClientProvider,
    @InjectRepository(ConnectedAccountEntity)
    private readonly connectedAccountRepository: Repository<ConnectedAccountEntity>,
  ) {}

  private assertKey(key: string | undefined) {
    const expected = process.env.VS_AGENDA_KEY ?? '';
    const given = key ?? '';

    if (
      expected.length < 16 ||
      given.length !== expected.length ||
      !timingSafeEqual(Buffer.from(given), Buffer.from(expected))
    ) {
      throw new HttpException('forbidden', HttpStatus.FORBIDDEN);
    }
  }

  private async findGoogleAccount(email: string) {
    const accounts = await this.connectedAccountRepository.find({
      where: { provider: ConnectedAccountProvider.GOOGLE },
    });
    const normalizedEmail = email.trim().toLowerCase();
    const matches = accounts.filter(
      (account) =>
        account.handle?.toLowerCase() === normalizedEmail ||
        (account.handleAliases ?? []).some(
          (alias) => alias.toLowerCase() === normalizedEmail,
        ),
    );

    // prefer an account whose last token refresh did not fail
    return (
      matches.find((account) => !isDefined(account.authFailedAt)) ?? matches[0]
    );
  }

  @Get('contas')
  async listAccounts(@Headers('x-vs-key') key: string | undefined) {
    this.assertKey(key);
    const accounts = await this.connectedAccountRepository.find({
      where: { provider: ConnectedAccountProvider.GOOGLE },
    });

    return accounts.map((account) => ({
      handle: account.handle,
      authFailed: isDefined(account.authFailedAt),
    }));
  }

  @Post('eventos')
  async createEvent(
    @Headers('x-vs-key') key: string | undefined,
    @Body() body: CreateEventBody,
  ) {
    this.assertKey(key);

    if (!body?.ownerEmail || !body.start || !body.end || !body.summary) {
      throw new HttpException(
        'ownerEmail, summary, start e end são obrigatórios',
        HttpStatus.BAD_REQUEST,
      );
    }

    const account = await this.findGoogleAccount(body.ownerEmail);

    if (!isDefined(account)) {
      throw new HttpException(
        `${body.ownerEmail} não conectou a conta Google no CRM (Configurações → Contas)`,
        HttpStatus.UNPROCESSABLE_ENTITY,
      );
    }

    const auth = await this.googleOAuth2ClientProvider.getClient(account.id);
    const calendar = google.calendar({ version: 'v3', auth });
    const timeZone = body.timeZone ?? 'America/Sao_Paulo';

    try {
      const { data } = await calendar.events.insert({
        calendarId: 'primary',
        conferenceDataVersion: 1,
        sendUpdates: 'all',
        requestBody: {
          summary: body.summary,
          description: body.description,
          start: { dateTime: body.start, timeZone },
          end: { dateTime: body.end, timeZone },
          attendees: (body.attendees ?? [])
            .filter((email) => isDefined(email) && email.includes('@'))
            .map((email) => ({ email })),
          conferenceData: {
            createRequest: {
              requestId: randomUUID(),
              conferenceSolutionKey: { type: 'hangoutsMeet' },
            },
          },
          reminders: { useDefault: true },
        },
      });

      return {
        id: data.id,
        htmlLink: data.htmlLink,
        hangoutLink: data.hangoutLink,
        organizer: account.handle,
      };
    } catch (error) {
      this.logger.error(
        `Google Calendar insert failed for ${account.handle}: ${(error as Error).message}`,
      );
      throw new HttpException(
        `Google recusou o evento: ${(error as Error).message}`,
        HttpStatus.BAD_GATEWAY,
      );
    }
  }
}
